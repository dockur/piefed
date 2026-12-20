# This file is part of PieFed, which is licensed under the GNU Affero General Public License (AGPL) version 3.0.
# You should have received a copy of the GPL along with this program. If not, see <http://www.gnu.org/licenses/>.
import logging
import os
import shutil
import time

from flask import Response, current_app, g, request, abort
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, REGISTRY, generate_latest
from prometheus_client.core import GaugeMetricFamily

from app import cache, celery
from app.constants import VERSION
from app.metrics import bp
from app.utils import ip_address

REQUESTS_TOTAL = Counter('piefed_http_requests_total', 'Total HTTP requests', ['method', 'path', 'status'])
REQUEST_DURATION = Histogram('piefed_http_request_duration_seconds', 'HTTP request latency', ['method', 'path'])
REQUESTS_IN_PROGRESS = Gauge('piefed_http_requests_in_progress', 'HTTP requests currently being served')


class SiteStatsCollector:
    """Collects instance-wide stats from the database at scrape time.

    Cached via flask_caching because the COUNT(*) queries are not cheap.
    Each cached collector needs its own key_prefix: the default key is
    view/<request.path>, which all of them would share during a scrape.
    """

    def describe(self):
        # registration must not trigger database queries
        return iter([])

    @cache.cached(timeout=60, key_prefix='metrics_site_stats')
    def _collect_stats(self):
        from app.activitypub.util import users_total, active_month, new_users_24h, new_posts_24h, new_comments_24h, \
            local_posts, local_comments, local_communities, known_piefed_instances, known_threadiverse_instances
        return {
            'users_total': users_total(),
            'users_active_month': active_month(),
            'users_new_24h': new_users_24h(),
            'posts_new_24h': new_posts_24h(),
            'comments_new_24h': new_comments_24h(),
            'posts_local': local_posts(),
            'comments_local': local_comments(),
            'communities_local': local_communities(),
            'known_piefed_instances': known_piefed_instances(),
            'known_threadiverse_instances': known_threadiverse_instances(),
        }

    def collect(self):
        build_info = GaugeMetricFamily('piefed_build_info', 'PieFed build information', labels=['version'])
        build_info.add_metric([VERSION], 1)
        yield build_info
        try:
            stats = self._collect_stats()
        except Exception as e:
            logging.getLogger(__name__).error(f'metrics: failed to collect site stats: {e}')
            return
        yield GaugeMetricFamily('piefed_users_total', 'Local verified users', value=stats['users_total'])
        yield GaugeMetricFamily('piefed_users_active_month', 'Local users active in the last month',
                                value=stats['users_active_month'])
        yield GaugeMetricFamily('piefed_new_users_24h', 'New local accounts created in the last 24 hours',
                                 value=stats['users_new_24h'])
        yield GaugeMetricFamily('piefed_new_posts_24h', 'Posts created in the last 24 hours',
                                value=stats['posts_new_24h'])
        yield GaugeMetricFamily('piefed_new_comments_24h', 'Comments created in the last 24 hours',
                                value=stats['comments_new_24h'])
        yield GaugeMetricFamily('piefed_posts_local', 'Local posts', value=stats['posts_local'])
        yield GaugeMetricFamily('piefed_comments_local', 'Local comments', value=stats['comments_local'])
        yield GaugeMetricFamily('piefed_communities_local', 'Local communities', value=stats['communities_local'])
        known_instances = GaugeMetricFamily('piefed_known_instances', 'PieFed instances', labels=['software'])
        known_instances.add_metric(['piefed'], stats['known_piefed_instances'])
        yield known_instances
        yield GaugeMetricFamily('piefed_threadiverse_instances', 'Threadiverse instances',
                                value=stats['known_threadiverse_instances'])


REGISTRY.register(SiteStatsCollector())


class CeleryStatsCollector:
    """Reports celery task states, queried from the workers via the broker at scrape time.

    'reserved' tasks have been prefetched by a worker but not started yet,
    'active' tasks are currently executing, and queue depth counts messages
    still waiting in the broker, unread by any worker. Cached via flask_caching
    because each inspect call is a broker round trip that waits for worker
    replies. If no worker replies, the task state metrics are absent
    rather than zero.
    """

    INSPECT_TIMEOUT_SECONDS = 1.0
    # queues the deployment's workers consume, see entrypoint_celery.sh
    QUEUES = ('celery', 'background', 'send')

    def describe(self):
        # registration must not contact the broker
        return iter([])

    @cache.cached(timeout=30, key_prefix='metrics_celery_stats')
    def _collect_stats(self):
        from app.utils import get_redis_connection
        inspector = celery.control.inspect(timeout=self.INSPECT_TIMEOUT_SECONDS)
        # queue depth must be read from the broker redis, not the cache redis (redis_client)
        broker_redis = get_redis_connection(current_app.config['CELERY_BROKER_URL'])
        return {
            'active': inspector.active() or {},
            'reserved': inspector.reserved() or {},
            'queue_depth': {queue: broker_redis.llen(queue) for queue in self.QUEUES},
            'broker_db': broker_redis.connection_pool.connection_kwargs.get('db', 0),
        }

    def collect(self):
        try:
            stats = self._collect_stats()
        except Exception as e:
            logging.getLogger(__name__).error(f'metrics: failed to collect celery stats: {e}')
            return
        for state, help_text in (('active', 'Celery tasks currently executing'),
                                 ('reserved', 'Celery tasks prefetched by workers, waiting to execute')):
            family = GaugeMetricFamily(f'piefed_celery_tasks_{state}', help_text, labels=['worker'])
            for worker, tasks in stats[state].items():
                family.add_metric([worker], len(tasks))
            yield family
        queue_depth = GaugeMetricFamily('piefed_celery_queue_depth',
                                        'Messages waiting in celery broker queues, unread by any worker',
                                        labels=['queue', 'db'])
        for queue, depth in stats['queue_depth'].items():
            queue_depth.add_metric([queue, stats['broker_db']], depth)
        yield queue_depth


REGISTRY.register(CeleryStatsCollector())


class CacheStatsCollector:
    """Counts keys in the cache redis DB, via the app's shared redis_client
    (same deferred-import pattern as shared_inbox). redis_client follows
    CACHE_REDIS_URL, which is the DB flask_caching uses with the current
    config. DBSIZE counts every key in the DB, not only cache keys. Absent
    when the cache backend is not redis.
    """

    def describe(self):
        return iter([])

    @cache.cached(timeout=30, key_prefix='metrics_cache_stats')
    def _collect_stats(self):
        from app import redis_client
        from flask_caching.backends.rediscache import RedisCache
        if not isinstance(cache.cache, RedisCache):
            return None
        return {
            'keys': redis_client.dbsize(),
            'db': redis_client.connection_pool.connection_kwargs.get('db', 0),
        }

    def collect(self):
        try:
            stats = self._collect_stats()
        except Exception as e:
            logging.getLogger(__name__).error(f'metrics: failed to collect cache stats: {e}')
            return
        if stats is None:
            return
        family = GaugeMetricFamily('piefed_cache_redis_keys',
                                   'Keys in the redis DB used by flask_caching (all keys in the DB)',
                                   labels=['db'])
        family.add_metric([stats['db']], stats['keys'])
        yield family


REGISTRY.register(CacheStatsCollector())


class SystemStatsCollector:
    """Reports the host stats shown on the admin home page: load average
    and disk space of the working directory. These are cheap syscalls,
    so they are collected fresh on every scrape."""

    def describe(self):
        return iter([])

    def collect(self):
        try:
            load1, load5, load15 = os.getloadavg()
            usage = shutil.disk_usage(os.getcwd())
        except Exception as e:
            logging.getLogger(__name__).error(f'metrics: failed to collect system stats: {e}')
            return
        load = GaugeMetricFamily('piefed_system_load_average', 'System load average', labels=['period'])
        for period, value in (('1m', load1), ('5m', load5), ('15m', load15)):
            load.add_metric([period], value)
        yield load
        disk = GaugeMetricFamily('piefed_disk_space_bytes', 'Disk space of the working directory',
                                 labels=['state'])
        for state, value in (('total', usage.total), ('used', usage.used), ('free', usage.free)):
            disk.add_metric([state], value)
        yield disk
        yield GaugeMetricFamily('piefed_disk_used_percent', 'Disk space used, percent',
                                value=usage.used / usage.total * 100)


REGISTRY.register(SystemStatsCollector())


@bp.before_app_request
def metrics_before_request():
    g._metrics_start_time = time.perf_counter()
    REQUESTS_IN_PROGRESS.inc()


@bp.after_app_request
def metrics_after_request(response):
    g._metrics_status = response.status_code
    return response


@bp.teardown_app_request
def metrics_teardown_request(exception):
    # teardown runs even when a view raised, so failures are counted too
    REQUESTS_IN_PROGRESS.dec()
    start_time = g.get('_metrics_start_time', None)
    if start_time is None:
        return
    status = g.get('_metrics_status', 500)
    path = request.url_rule.rule if request.url_rule else 'unmatched'
    REQUESTS_TOTAL.labels(method=request.method, path=path, status=status).inc()
    REQUEST_DURATION.labels(method=request.method, path=path).observe(time.perf_counter() - start_time)


@bp.route('/metrics', methods=['GET'])
def metrics():
    if not current_app.config['ENABLE_METRICS']:
        abort(404)

    if allowed_ips := current_app.config['METRICS_ALLOWED_IPS']:
        client_ip = ip_address()
        allowed = False
        for entry in allowed_ips.split(','):
            entry = entry.strip()
            if not entry:
                continue
            if client_ip == entry:
                allowed = True

        if not allowed:
            abort(403)

    return Response(generate_latest(REGISTRY), content_type=CONTENT_TYPE_LATEST)
