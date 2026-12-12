from datetime import timezone, timedelta
from random import randint

import flask
from flask import redirect, url_for, flash, request, make_response, current_app, abort, g
from flask_babel import _
from flask_login import current_user
from sqlalchemy import desc, or_, text

from app import db, constants
from app.constants import POST_STATUS_REVIEWING
from app.feed.routes import get_all_child_feed_ids
from app.inoculation import inoculation
from app.models import Post, Community, Tag, post_tag, Topic, FeedItem, Feed, utcnow
from app.tag import bp
from app.topic.routes import get_all_child_topic_ids
from app.utils import render_template, permission_required, user_filters_posts, blocked_or_banned_instances, \
    blocked_users, \
    blocked_domains, \
    blocked_communities, login_required, moderating_communities_ids, community_membership_private, \
    login_required_if_private_instance
from app.rss_extras import RSSFeed


@bp.route('/tag/<tag>', methods=['GET'])
@login_required_if_private_instance
def show_tag(tag):
    page = request.args.get('page', 1, type=int)
    category = request.args.get('category', '')
    category_id = request.args.get('category_id', type=int)

    tag = Tag.query.filter(Tag.name == tag.lower()).first()
    if tag:

        posts = Post.query.join(Community, Community.id == Post.community_id). \
            join(post_tag, post_tag.c.post_id == Post.id).filter(post_tag.c.tag_id == tag.id). \
            filter(Community.banned == False, Post.deleted == False, Post.status > POST_STATUS_REVIEWING,
                   Post.private == False)

        if current_user.is_anonymous or current_user.ignore_bots == 1:
            posts = posts.filter(Post.from_bot == False)

        if current_user.is_authenticated:
            if current_user.ignore_reposters == 1:
                posts = posts.filter(Post.from_reposter == False)
            domains_ids = blocked_domains(current_user.id)
            if domains_ids:
                posts = posts.filter(or_(Post.domain_id.not_in(domains_ids), Post.domain_id == None))
            instance_ids = blocked_or_banned_instances(current_user.id)
            if instance_ids:
                posts = posts.filter(or_(Post.instance_id.not_in(instance_ids), Post.instance_id == None))
            community_ids = blocked_communities(current_user.id)
            if community_ids:
                posts = posts.filter(Post.community_id.not_in(community_ids))
            # filter blocked users
            blocked_accounts = blocked_users(current_user.id)
            if blocked_accounts:
                posts = posts.filter(Post.user_id.not_in(blocked_accounts))
            content_filters = user_filters_posts(current_user.id)
            posts = posts.filter(or_(Community.private == False, Community.id.in_(community_membership_private(current_user.id))))
        else:
            posts = posts.filter(Community.private == False)
            content_filters = {}

        community_ids = []
        if category and category == 'community' and category_id:
            posts = posts.filter(Post.community_id == category_id)
        elif category and category == 'topic' and category_id:
            topic = Topic.query.get_or_404(category_id)
            # get posts from communities in that topic
            if topic.show_posts_in_children:  # include posts from child topics
                topic_ids = get_all_child_topic_ids(topic)
            else:
                topic_ids = [topic.id]

            community_ids = db.session.execute(
                text('SELECT id FROM community WHERE banned is false AND topic_id IN :topic_ids'),
                {'topic_ids': tuple(topic_ids)}).scalars()

            posts = posts.filter(Post.community_id.in_(community_ids))

        elif category and category == 'feed' and category_id:
            feed = Feed.query.get_or_404(category_id)
            # get the feed_ids
            if feed.show_posts_in_children:  # include posts from child feeds
                feed_ids = get_all_child_feed_ids(feed)
            else:
                feed_ids = [feed.id]

            # for each feed get the community ids (FeedItem) in the feed
            # used for the posts searching
            for fid in feed_ids:
                feed_items = FeedItem.query.join(Feed, FeedItem.feed_id == fid).all()
                for item in feed_items:
                    community_ids.append(item.community_id)

            posts = posts.filter(Post.community_id.in_(community_ids))

        posts = posts.order_by(desc(Post.posted_at))

        # pagination
        posts = posts.paginate(page=page, per_page=50, error_out=False)
        next_url = url_for('tag.show_tag', tag=tag.name, page=posts.next_num,
                           category=category, category_id=category_id) if posts.has_next else None
        prev_url = url_for('tag.show_tag', tag=tag.name, page=posts.prev_num,
                           category=category, category_id=category_id) if posts.has_prev and page != 1 else None

        return render_template('tag/tag.html', tag=tag, title=tag.name, posts=posts,
                               POST_TYPE_IMAGE=constants.POST_TYPE_IMAGE, POST_TYPE_LINK=constants.POST_TYPE_LINK,
                               POST_TYPE_VIDEO=constants.POST_TYPE_VIDEO,
                               next_url=next_url, prev_url=prev_url,
                               content_filters=content_filters, category=category, category_id=category_id,
                               moderated_community_ids=moderating_communities_ids(current_user.get_id()),
                               rss_feed=f"{current_app.config['SERVER_URL']}/tag/{tag.name}/feed",
                               rss_feed_name=f"#{tag.display_as} on {g.site.name}",
                               inoculation=inoculation[randint(0, len(inoculation) - 1)] if g.site.show_inoculation_block else None,
                               )
    else:
        abort(404)


@bp.route('/tag/<tag>/feed', methods=['GET'])
def show_tag_rss(tag):
    tag = Tag.query.filter(Tag.name == tag.lower()).first()
    if tag:
        posts = Post.query.join(Community, Community.id == Post.community_id). \
            join(post_tag, post_tag.c.post_id == Post.id).filter(post_tag.c.tag_id == tag.id). \
            filter(Community.banned == False, Post.deleted == False, Post.status > POST_STATUS_REVIEWING)

        if current_user.is_anonymous or current_user.ignore_bots == 1:
            posts = posts.filter(Post.from_bot == False)
        posts = posts.filter(Community.private == False)
        posts = posts.order_by(desc(Post.posted_at)).limit(20).all()

        server_url = current_app.config['SERVER_URL']
        image =  f"{server_url}{g.site.logo_152}" if g.site.logo_152 \
                          else f"{server_url}/static/images/apple-touch-icon.png"
        feed = RSSFeed(title = f'#{tag.display_as} on {g.site.name}',
                       link = f"{server_url}/tag/{tag.name}",
                       description = ' ',
                       logo = image,
                       self_link = f"{server_url}/tag/{tag.name}/feed"
                     )

        if language := request.args.get('lang'):    # filter by language
            posts = [post for post in posts if post.language_code() == language]

        response = make_response(feed.create_feed(posts, server_url))
        response.headers.set('Content-Type', 'application/rss+xml')
        return response
    else:
        abort(404)


@bp.route('/tags', methods=['GET'])
@login_required_if_private_instance
def tags():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')

    tags = Tag.query.filter_by(banned=False)
    if search != '':
        tags = tags.filter(Tag.name.ilike(f'%{search}%'))
    tags = tags.order_by(desc(Tag.post_count))
    tags = tags.paginate(page=page, per_page=100, error_out=False)

    ban_visibility_permission = False

    if current_user.is_authenticated and current_user.is_admin_or_staff():
        ban_visibility_permission = True

    next_url = url_for('tag.tags', page=tags.next_num) if tags.has_next else None
    prev_url = url_for('tag.tags', page=tags.prev_num) if tags.has_prev and page != 1 else None

    return render_template('tag/tags.html', title='All known tags', tags=tags,
                           next_url=next_url, prev_url=prev_url, search=search,
                           ban_visibility_permission=ban_visibility_permission)


@bp.route('/tags/banned', methods=['GET'])
@login_required
def tags_blocked_list():
    if not current_user.trustworthy():
        abort(404)

    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')

    tags = Tag.query.filter_by(banned=True)
    if search != '':
        tags = tags.filter(Tag.name.ilike(f'%{search}%'))
    tags = tags.order_by(Tag.name)
    tags = tags.paginate(page=page, per_page=100, error_out=False)

    next_url = url_for('tag.tags', page=tags.next_num) if tags.has_next else None
    prev_url = url_for('tag.tags', page=tags.prev_num) if tags.has_prev and page != 1 else None

    return render_template('tag/tags_blocked.html', title='Tags blocked on this instance', tags=tags,
                           next_url=next_url, prev_url=prev_url, search=search)


@bp.route('/tag/<tag>/ban', methods=['POST'])
@login_required
@permission_required('manage users')
def tag_ban(tag):
    tag = Tag.query.filter(Tag.name == tag.lower()).first()
    if tag:
        tag.banned = True
        db.session.commit()
        # tag.purge_content()
        flash(_('%(name)s banned for all users and all content deleted.', name=tag.name))
        return redirect(url_for('tag.tags'))


@bp.route('/tag/<tag>/unban', methods=['POST'])
@login_required
@permission_required('manage users')
def tag_unban(tag):
    tag = Tag.query.filter(Tag.name == tag.lower()).first()
    if tag:
        tag.banned = False
        db.session.commit()
        flash(_('%(name)s un-banned for all users.', name=tag.name))
        return redirect(url_for('tag.show_tag', tag=tag.name))


@bp.route('/tags/cloud')
@bp.route('/tags/cloud/<type>/<int:category_id>', methods=['GET'])
@login_required_if_private_instance
def tag_cloud(type=None, category_id=None):
    TAG_CLOUD_MAX_TAGS = 50  # max tags in a community/topic/feed tag cloud
    GLOBAL_TAG_CLOUD_MAX_TAGS = 100  # max tags in the global (all communities) tag cloud
    community = None
    topic = None
    feed = None
    community_ids = []
    global_scope = type is None
    view = request.args.get('view', 'cloud')
    page = int(request.args.get('page', 1))

    if type == 'community':
        community = Community.query.get_or_404(category_id)
        community_ids.append(community.id)
    elif type == 'topic':
        topic = Topic.query.get_or_404(category_id)
        # get posts from communities in that topic
        if topic.show_posts_in_children:  # include posts from child topics
            topic_ids = get_all_child_topic_ids(topic)
        else:
            topic_ids = [topic.id]
        community_ids = db.session.execute(
            text('SELECT id FROM community WHERE banned is false AND topic_id IN :topic_ids'),
            {'topic_ids': tuple(topic_ids)}).scalars()
    elif type == 'feed':
        feed = Feed.query.get_or_404(category_id)
        # get the feed_ids
        if feed.show_posts_in_children:  # include posts from child feeds
            feed_ids = get_all_child_feed_ids(feed)
        else:
            feed_ids = [feed.id]

        # for each feed get the community ids (FeedItem) in the feed
        # used for the posts searching
        for fid in feed_ids:
            feed_items = FeedItem.query.join(Feed, FeedItem.feed_id == fid).all()
            for item in feed_items:
                community_ids.append(item.community_id)

    # Get tags with post counts
    if global_scope:
        # the global cloud only shows tags used in posts from the last month
        one_month_ago = utcnow() - timedelta(days=30)
        tags_query = db.session.query(Tag, Tag.post_count.label('num_posts')). \
            filter(Tag.banned == False, Tag.post_count > 0). \
            filter(Tag.id.in_(
                db.session.query(post_tag.c.tag_id). \
                    join(Post, Post.id == post_tag.c.post_id). \
                    join(Community, Community.id == Post.community_id). \
                    filter(Post.deleted == False, Post.posted_at >= one_month_ago,
                           Community.banned == False, Community.private == False)
            ))
    else:   # communities can't use tag.post_count because they only contain a subset of all posts
        tags_query = db.session.query(Tag, db.func.count(Post.id).label('num_posts')). \
            filter(Tag.banned == False). \
            join(post_tag, post_tag.c.tag_id == Tag.id). \
            join(Post, Post.id == post_tag.c.post_id). \
            filter(Post.community_id.in_(community_ids), Post.deleted == False). \
            group_by(Tag.id)

    tag_list_results = tags_query.paginate(page=page, per_page=50, error_out=False)
    if global_scope:
        next_url = url_for('tag.tag_cloud', view='list',
                           page=tag_list_results.next_num) if tag_list_results.has_next else None
        prev_url = url_for('tag.tag_cloud', view='list',
                           page=tag_list_results.prev_num) if tag_list_results.has_prev and page != 1 else None
    else:
        next_url = url_for('tag.tag_cloud', type=type, category_id=category_id, view='list',
                           page=tag_list_results.next_num) if tag_list_results.has_next else None
        prev_url = url_for('tag.tag_cloud', type=type, category_id=category_id, view='list',
                           page=tag_list_results.prev_num) if tag_list_results.has_prev and page != 1 else None

    cloud_limit = GLOBAL_TAG_CLOUD_MAX_TAGS if global_scope else TAG_CLOUD_MAX_TAGS
    tag_results = tags_query.order_by(db.desc('num_posts')).limit(cloud_limit).all()

    # Prepare tag data for JavaScript
    tags_data = []
    tag_ids = []
    for tag, num_posts in tag_results:
        tags_data.append({
            'id': tag.id,
            'text': tag.name,
            'numPosts': num_posts
        })
        tag_ids.append(tag.id)

    # Calculate tag relationships (co-occurrence in posts)
    relationships = {}
    if tag_ids:
        # Find all posts with multiple tags and count co-occurrences
        for tag1_id in tag_ids:
            # Find posts that contain this tag
            posts_with_tag1 = db.session.query(post_tag.c.post_id).filter(
                post_tag.c.tag_id == tag1_id
            ).join(Post, Post.id == post_tag.c.post_id)
            if global_scope:
                posts_with_tag1 = posts_with_tag1. \
                    join(Community, Community.id == Post.community_id). \
                    filter(Community.banned == False, Community.private == False,
                           Post.deleted == False)
            else:
                posts_with_tag1 = posts_with_tag1.filter(
                    Post.community_id.in_(community_ids),
                    Post.deleted == False
                )
            posts_with_tag1 = posts_with_tag1.subquery()

            # Find other tags that appear in the same posts
            cooccurrence_counts = db.session.query(
                post_tag.c.tag_id.label('tag2_id'),
                db.func.count().label('count')
            ).filter(
                post_tag.c.post_id.in_(db.select(posts_with_tag1.c.post_id)),
                post_tag.c.tag_id.in_(tag_ids),
                post_tag.c.tag_id != tag1_id
            ).group_by(post_tag.c.tag_id).all()

            if cooccurrence_counts:
                relationships[tag1_id] = {
                    tag2_id: count for tag2_id, count in cooccurrence_counts
                }

    return render_template('tag/tag_cloud.html', title='Global tags' if global_scope else f'{type.capitalize()} tags',
                           community=community, topic=topic, feed=feed, tag_list=tag_list_results,
                           next_url=next_url, prev_url=prev_url, tags_data=tags_data, view=view,
                           tag_relationships=relationships, category=type, category_id=category_id)


@bp.route('/tags/posts/<int:tag_id>')
@login_required_if_private_instance
def tag_posts(tag_id):
    posts = Post.query.join(Community, Community.id == Post.community_id). \
        join(post_tag, post_tag.c.post_id == Post.id).filter(post_tag.c.tag_id == tag_id). \
        filter(Community.banned == False, Post.deleted == False, Post.status > POST_STATUS_REVIEWING)

    if current_user.is_authenticated:
        # filter domains and instances
        domains_ids = blocked_domains(current_user.id)
        if domains_ids:
            posts = posts.filter(or_(Post.domain_id.not_in(domains_ids), Post.domain_id == None))
        instance_ids = blocked_or_banned_instances(current_user.id)
        if instance_ids:
            posts = posts.filter(or_(Post.instance_id.not_in(instance_ids), Post.instance_id == None))
        community_ids = blocked_communities(current_user.id)
        if community_ids:
            posts = posts.filter(Post.community_id.not_in(community_ids))

        # filter blocked users
        blocked_accounts = blocked_users(current_user.id)
        if blocked_accounts:
            posts = posts.filter(Post.user_id.not_in(blocked_accounts))

        # filter language
        if current_user.read_language_ids:
            posts = posts.filter(Post.language_id.in_(tuple(current_user.read_language_ids)))

    if community_id := request.args.get('community_id'):
        posts = posts.filter(Post.community_id == int(community_id))

    if topic_id := request.args.get('topic_id'):
        topic = Topic.query.get(topic_id)
        # get posts from communities in that topic
        if topic.show_posts_in_children:  # include posts from child topics
            topic_ids = get_all_child_topic_ids(topic)
        else:
            topic_ids = [topic.id]
        community_ids = db.session.execute(text('SELECT id FROM community WHERE banned is false AND topic_id IN :topic_ids'),
                                           {'topic_ids': tuple(topic_ids)}).scalars()
        posts = posts.filter(Post.community_id.in_(community_ids))

    if feed_id := request.args.get('feed_id'):
        feed = Feed.query.get(feed_id)
        # get the feed_ids
        if feed.show_posts_in_children:  # include posts from child feeds
            feed_ids = get_all_child_feed_ids(feed)
        else:
            feed_ids = [feed.id]

        # for each feed get the community ids (FeedItem) in the feed
        # used for the posts searching
        feed_community_ids = []
        for fid in feed_ids:
            feed_items = FeedItem.query.join(Feed, FeedItem.feed_id == fid).all()
            for item in feed_items:
                feed_community_ids.append(item.community_id)
        posts = posts.filter(Post.community_id.in_(feed_community_ids))

    if current_user.is_anonymous or current_user.ignore_bots == 1:
        posts = posts.filter(Post.from_bot == False)
    if current_user.is_authenticated and current_user.ignore_reposters == 1:
        posts = posts.filter(Post.from_reposter == False)
    posts = posts.order_by(desc(Post.posted_at)).limit(70).all()

    return flask.render_template('tag/tag_posts.html', posts=posts)
