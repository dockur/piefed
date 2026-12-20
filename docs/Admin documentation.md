# Admin Area Settings Reference

## Admin Home - /admin

The admin landing page. Shows:

- **Resource usage** - Load average (1/5/15 min, highlighted red when above the CPU core count) and disk storage used (highlighted red above 95%).
- **Post translation** - Languages available from the configured `TRANSLATE_ENDPOINT` service, if any.
- **Installed plugins** - Table of loaded plugins with version, description, source URL and registered hooks.
- **Scheduled task (cron) warnings** - A warning banner is flashed if any maintenance cron task has not run within its expected frequency.

## Site Profile - /admin/site

- **Site Name** - The display name of the instance, shown in the page title, header and federation metadata. It is also used as the sender name on outgoing emails (`<site name> <MAIL_FROM>`).
- **Tagline** - A short description of the instance shown alongside the site name. It appears in the "About <site name>" block on the home page and as the page's meta description.
- **Icon** - Upload a new site icon (jpg, jpeg, png, webp or svg); 512px and 192px versions are generated automatically for favicons and app manifests. Both sizes are regenerated from the uploaded file each time you save, and are served from `/static/media/` via the `logo_512`/`logo_192` settings.
- **Sidebar** - Free-text (markdown) content shown in the sidebar of the home page. The markdown is rendered to HTML once at save time and cached for display.
- **About** - Longer "about this instance" text (markdown), typically shown on an about page.
- **Announcement at top of home page** - A markdown banner displayed at the top of the home page for all visitors. Saved both as raw markdown and pre-rendered HTML; the rendered HTML is what is displayed to visitors.
- **Legal information** - Legal/privacy text (markdown) shown in the footer or legal page. 
- **Terms of service url** - Link to an external terms-of-service page (max 255 chars). Linked to from the site footer.
- **General instance contact email address** - Public contact address for the instance; required. Used, for example, as the reply-to address on notification emails sent by the instance.

## Misc Settings - /admin/misc

- **Enable downvotes** - Turns the downvote button on or off instance-wide. When off, downvote actions are rejected for everyone, so no downvotes can be cast anywhere on the instance.
- **Ignore comments that are just a gif reaction** - GIF-only reply comments don't decrease the author's reputation. In practice the reply is rejected outright with a "Gif comment ignored" validation error, so it is never stored.
- **Stop local 4chan screenshot posts and notify about remote ones** - Blocks image posts that look like 4chan screenshots locally and sends a notification when a remote one arrives. Detection uses the `CHAN_DETECTION_ENDPOINT` service and only applies to images under 2000px in toxic communities, since larger images tend to be real photos.
- **Filter out comments that are simply a form of "this"** - Hides low-effort "this" agreement comments. Only the exact bodies "this", "this." and "this!" match; such replies are rejected with a "Low quality reply" error.
- **Meme communities = low-quality** - Treats all meme communities as low-quality, so upvotes there don't add to reputation. Any community whose name contains "gifs" is automatically flagged low-quality.
- **Allow local image posts** - Permits image posts hosted on this instance (as opposed to link-only posts). When off, image uploads are rejected on local communities only; remote communities and link posts are unaffected.
- **Allow video file uploads** - Controls who can upload video files directly: no one, only user ID 1, admins and staff, or any user. Enforced by `can_upload_video()`: "user 1" means only the account with ID 1, "admins" means admin/staff, "users" means any logged-in user.
- **Allow NSFW communities** - Permits communities flagged NSFW to exist and be browsed (subject to country restrictions). When off, federated content flagged `sensitive` is discarded and the NSFW display option is hidden during onboarding.
- **Allow NSFL communities and posts** - Permits NSFL (gore/disturbing) communities and posts. When off, NSFL posts cannot be created locally and federated activities tagged `nsfl` are discarded.
- **Bar people from these countries from accessing NSFW and NSFL content** - Two-letter country codes, one per line; users from these countries cannot view NSFW/NSFL content. The check compares the visitor's IP-derived country against this list.
- **Only admins can create new local communities** - Restricts community creation to admins. The create-community option is hidden from non-admin users, who cannot create communities at all.
- **Notify admins about reports, not just moderators** - Sends report notification emails to admin addresses in addition to the moderators of the affected community.
- **Require new accounts to verify their email address** - New registrations must confirm their email before they can use the account. Unverified accounts stay in a pending state (login status -1) until they click the confirmation link.
- **Require CAPTCHA for new account registration** - Shows a CAPTCHA on the registration form. Registration attempts without a solved CAPTCHA are rejected, which blocks most automated signups.
- **Registration mode** - Open (anyone can register), Require application (users must answer a question and be approved), or Closed (no new registrations). Closed refuses registrations outright; RequireApplication stores an application (with the applicant's answer) for admin review on the Registration Applications page.
- **Question to ask people applying for an account** - The question shown on the registration application form when mode is Require application. The answer is required (up to 512 chars) and is shown to admins when reviewing the application.
- **Registration approved email** - Template of the email sent to users when their registration application is approved. Used as the body of the approval email.
- **Manually approve posts by new accounts** - Posts by newly created accounts are held for moderator approval before becoming visible. Despite the name, this does not ban anyone: it flags new users so their posts land in the approval queue.
- **Provide a list of topics to subscribe to** - Shows a topic-selection step during onboarding so new users subscribe to topics. The step only appears if at least one topic exists.
- **Filter setup during onboarding** - Shows the local/all filter selection during onboarding. Adds a filter-choice step to the new-user onboarding flow.
- **Ignore registrations from these countries** - Automatically declines registrations from the listed two-letter country codes. Applies to both regular and OAuth registrations, based on the IP-derived country.
- **Block registrations from these referrers (one per line)** - Rejects registrations whose HTTP referrer matches one of these values. The submitted referrer is checked against this list during registration.
- **Warn if new account banned from these instances** - During registration, checks whether the username/email is banned on the listed instances and warns. After an application is submitted, a background task queries each listed instance's `/api/is_ip_banned` endpoint with the applicant's IP.
- **Primary language** - The default language of the instance interface. Used as the fallback language when filtering posts by language in the feeds.
- **Default theme** - The theme applied to visitors who haven't chosen one. Falls back to `piefed` when unset.
- **Additional CSS** - Custom CSS appended to every page. Injected into the `<head>` of the base template on every page (and post embeds).
- **Additional JS** - Custom JavaScript appended to every page. Injected at the end of the `<body>` in the base template on every page.
- **Trim read posts table after this many days** - Read-post history older than this many days is purged (default 180). A maintenance cron deletes rows older than this cutoff from the read-posts table.
- **Default home filter** - The feed shown by default on the home page: Local, Popular, or All. Used for logged-out visitors; logged-in users have their own per-user default.
- **Cache remote images locally** - Downloads and serves remote images from local storage instead of hotlinking. Applies to remote avatars, banners and post images, so they keep displaying even if the origin server disappears.
- **Report comments containing an em dash (—) from newly created users** - Automatically flags likely spam/AI comments that use an em dash from new accounts. When a very recently created account posts a comment containing an em dash, a report is automatically filed for moderators.
- **Limit em dash reports to just the first occurrence per user** - Only reports the first em-dash comment per user instead of every one. When on, only the first em-dash comment per user generates a report.
- **Log ActivityPub JSON for debugging** - Writes incoming/outgoing ActivityPub payloads to the log. Use with the `LOG_ACTIVITYPUB_TO_DB` environment variable (see last section). When enabled, payloads are stored on the activity records for inspection on the Activities page.
- **Show moderation actions publicly** - Makes the modlog visible to the public instead of only moderators. Controls the `public` flag passed to the modlog view.
- **Private instance - require login to browse** - Requires visitors to log in before viewing any content. Good for privacy. Anonymous visitors are redirected to login; ActivityPub federation requests are still accepted.
- **Show Rational Discourse Toolkit in sidebar** - Displays the inoculation/Rational Discourse Toolkit block in the sidebar. Shows a random inoculation message from `app/inoculation.py` on post and tag pages.
- **Allow non-admins to add remote communities** - Lets regular users add remote (federated) communities to the instance. When off, only admin/staff can add remote communities from search results.
- **Honeypot to block bad crawlers** - Enables a hidden honeypot field/trap that silently blocks bots and scrapers. Anonymous visitors whose IP has hit the hidden `/honey/*` trap too many times get a 403 (tracked via a Redis key).

## Close Instance - /admin/misc, bottom

- **Closing down announcement for home page** - The announcement shown when the instance is being shut down; submitting this form also sets registration to Closed and pauses federation for 10 years. The federation pause is implemented as a Redis key with a 10-year expiry, and the announcement is saved as both markdown and pre-rendered HTML.

## Instance Chooser - /admin/instance_chooser

- **Enable instance chooser** - Lists this instance on the public instance-chooser so people can discover it when picking a server. Also displays instance chooser on your instance. Also adds an instance-chooser page to your own instance, so visitors can compare servers from your site.
- **Retrieve list of instances from** - The server to fetch the canonical instance list from (defaults to piefed.social). A maintenance task downloads the instance list JSON from this server to build the chooser.
- **Publish instance list** - Crawls known instances and publishes this instance's own list for others to use. A cron crawls known instances' nodeinfo and publishes this instance's list; only effective when this server is the configured main list.
- **One-sentence elevator pitch** - Short description of the instance shown in the chooser listing (max 90 chars). Keep it to one punchy sentence, as that is all the space the chooser gives you.
- **Number of admins with emergency access** - How many admins can perform emergency actions, shown in the chooser. When greater than 1, the chooser entry shows an emergency-admin-access indicator.
- **Non-admins donate enough to pay for hosting** - Declares that donations cover hosting costs. Adds a donation-funded indicator to the chooser entry.
- **This instance has automated daily backups** - Declares that automated daily backups exist. Adds a daily-backups indicator to the chooser entry.

## Federation - /admin/federation

- **Federation mode** - Blocklist denies federation with the instances listed below; allowlist permits federation only with the listed instances. Stored as the `use_allowlist` setting and checked when processing incoming activities.
- **Allow federation with these instances** - One domain per line; only used in allowlist mode. Domains are stored in the allowed_instances table and checked before accepting activities from them.
- **Allowlist mode** - Weak only stops users adding remote communities from non-listed instances; Strong drops all activities from non-listed instances; Intense additionally drops content originally authored on non-listed instances even if relayed via an allowed one. Weak corresponds to level 0, Strong to 1 (drops activities at the inbox) and Intense to 2.
- **Deny federation with these instances** - One domain per line; all federation traffic with these instances is blocked in blocklist mode. Domains are stored in the banned_instances table.
- **Auto-defederate from any instance defederated by** - Subscribe to these instances' defederation lists; any instance they defederate from is automatically blocked here too. A maintenance cron syncs the DefederationSubscription records and applies their defederation lists to the local blocklist.
- **Discard all posts, comments and PMs with these phrases (one per line)** - Content containing any of these phrases is silently dropped. Incoming content is checked against each phrase before being stored.
- **Discard all posts and comments by users with these words in their name (one per line)** - Content from actors whose username contains any of these words is dropped. Checked on incoming activities via the `actor_blocked_words` setting.
- **Discard all posts and comments by users with these phrases in their bio (one per line)** - Content from actors whose profile bio contains any of these phrases is dropped. Checked on incoming activities via the `actor_bio_blocked_words` setting.
- **Automatically add new remote communities** - New communities discovered on federated instances are added automatically. Join them to make future posts arrive. New remote communities seen in federated traffic are added and subscribed to by user ID 1.

## Pre-load Communities - /admin/federation/preload

- **Number of Communities to add** - How many communities to pull from the recommended list and add to the instance (default 25). The list is fetched from data.lemmyverse.net, filtered to exclude already-known, NSFW, low-activity (<100 posts or <500 weekly active users) and banned-instance communities, sorted by weekly active users, and user ID 1 is subscribed to the top N.

## Remote Instance Scan - /admin/federation/remote_scan

- **Remote Server** - The domain of a remote server to scan for communities. Must be a full `https://domain.tld` URL of a Lemmy, Mbin or Piefed instance that is not on the ban list.
- **Number of Communities to add** - Maximum number of communities to import from that server (default 25). User ID 1 is subscribed to each qualifying community.
- **Communities must have at least this many posts** - Minimum post count for a community to qualify (default 100). Communities below the threshold are excluded from the candidates.
- **Communities must have at least this many active users in the past week** - Minimum weekly active users for a community to qualify (default 100). Read from the remote server's community counts.
- **Dry Run** - Simulates the scan and reports what would be added without adding anything. Flashes a summary of total, already-known, below-minimum and candidate community counts instead of subscribing.

## Import/Export Banned Lists - /admin/federation/ban_lists

- **Import Bans List Json File** - Upload a JSON file of banned instances/users exported from another instance to import those bans here. The file must have a `.json` extension and the import runs as a background task.
- **Export** - Downloads the current ban lists as a JSON file. The download includes banned or allowed instances (depending on federation mode), banned domains, banned tags and banned users, named `<SERVER_NAME>_bans.json`.

## Communities - /admin/communities

A table for administering all communities:

- **Sub-filters** - `/admin/communities/no-topic` (communities without a topic), `/admin/communities/low-quality` (low-quality/toxic communities), `/admin/communities/un-moderated` (communities without moderators). Each is a filtered listing of the same communities table.
- **Delete** - Each community can be deleted. Deletion is a POST-only action from the community's list page.

## Edit Community - /admin/communities, edit

- **Title** - Human-readable community title. The community's URL slug is derived from the title (plus the server name) when no explicit URL is set.
- **Url** - The community's short name/URL slug (required). Must be unique among local communities and becomes part of the community's ActivityPub ID.
- **Description** - Community description shown on its page. Rendered as markdown.
- **Icon image** - Upload a new community icon. Replaces the existing icon when saved.
- **Banner image** - Upload a new community banner. Shown at the top of the community page.
- **Rules** - The community rules text shown to posters on the post-creation form.
- **NSFW community** - Flags the community as NSFW. NSFW-flagged content is hidden entirely if the instance-wide NSFW setting is off.
- **Only AI-generated content** - Marks the community as exclusively for AI-generated content. Remote communities inherit this flag unless overridden below.
- **Banned - no new posts accepted** - Freezes the community; no new posts are accepted. Existing posts and comments remain visible.
- **Only accept posts from current instance** - Restricts posting to local users only. Remote users cannot create posts here.
- **Only moderators can post** - Restricts posting to the community's moderators. Regular members can still comment.
- **New moderators wanted** - Shows a "mods wanted" notice on the community. Purely informational; it does not change permissions.
- **Accept downvotes from** - Who can downvote in this community: everyone, nobody, community members, this instance, or trusted instances. Checked against the voter's actor when a downvote arrives.
- **Posts can be popular** - Allows the community's posts to appear in the Popular feed. Maps to the community's `show_popular` flag.
- **Posts show in All list** - Allows the community's posts to appear in the All feed. Maps to the community's `show_all` flag, which is also unset automatically for silenced instances.
- **Low quality / toxic - upvotes in here don't add to reputation** - Upvotes in this community don't count towards user reputation. Maps to the community's `low_quality` flag.
- **Retain content** - How long posts/comments are kept before automatic deletion (forever up to 10 years). A retention cron deletes content older than the chosen number of days.
- **Topic** - Assigns the community to a topic category. Topics drive the topic tree and onboarding suggestions.
- **Layout** - Default post layout for the community: list, masonry, or wide masonry. Individual users can override this in their own settings.
- **Posting warning** - A warning shown to users when they create a post here. Flashed at post-creation time (3-512 chars).
- **Posting warning override** - Overrides the warning for specific cases (e.g. certain user groups). When set, this text is flashed instead of the regular posting warning.
- **Languages** - Languages associated with the community. Used to filter communities and posts by language.
- **Override remote language setting** - Ignores the language setting inherited from a remote (federated) community. The local language assignment wins for federated communities.
- **Override remote AI content setting** - Ignores the AI-content flag inherited from a remote community. The local AI-content flag wins for federated communities.
- **Always show translation icon on posts** - Forces the translate button to be visible on every post. Otherwise it only appears for posts in a language the viewer doesn't read.
- **Old posts can be archived** - Allows old posts in the community to be archived. Maps to the community's `can_be_archived` flag used by the archiving cron.

## Move Community - /admin/communities, move

- **New url** - The new local URL slug to move the community to; must not already exist. Validated against existing local communities on submit.
- **Set new owner** - Transfers ownership of the community when it is moved. The new owner is the user selected in the move form; without it the original owner is kept.

## Topics - /admin/topics

List of topics, in a tree:

- **Import** - `/admin/topics/import` create topics based on a json file. Feel free to use https://join.piefed.social/piefed.social_topics.json. The JSON topic tree is created including child topics via `create_topic_and_children`.
- **Export** - `/admin/topics/export` downloads the whole topic tree as JSON. Served as `<SERVER_NAME>_topics.json`, serialized from the full topic hierarchy.
- **Delete** - Topics can be deleted from the list (POST-only action). Deletion removes the topic from the tree.

## Edit Topic - /admin/topics, add/edit

- **Name** - Human-readable topic name. Shown in the topic tree and topic listings.
- **Slug** - Short unique identifier that becomes part of the topic's URL. Required and used as the machine name.
- **Parent topic** - Assigns the topic under another topic, forming a hierarchy. Leave empty for a top-level topic.
- **Show posts from child topics** - Includes posts from all child topics when viewing this topic. When enabled, the topic page aggregates posts from its whole subtree.
- **Countries** - Two-letter country codes (one per line) the topic is associated with. Used to relate the topic to countries (e.g. regional topics).

## Topic Import - /admin/topics, import

- **Json file that was exported from another instance** - Imports a topic tree from a JSON export produced by another instance. The file must be a valid topic-tree JSON (as produced by `/admin/topics/export`).

## Edit Instance - /admin/instances, edit

- **Dormant** - Marks the remote instance as dormant (not actively federating). A cron periodically wakes dormant instances to retry federation, and incoming activity clears the flag.
- **Gone forever** - Marks the instance as permanently gone. Such instances are excluded from instance crawls and their content is a candidate for purging; the flag is also set automatically when a server returns HTTP 410 Gone.
- **Trusted** - Marks the instance as trusted; its users can downvote in communities that allow trusted instances. Trusted status is also taken into account when deciding whether remote users may send PMs to local users.
- **Silenced** - Mutes the instance: its content is accepted but not shown in local/all feeds. Silencing an instance automatically unsets `show_all` on its communities.
- **Hide from instance chooser** - Excludes the instance from the public instance-chooser list. Hidden (and banned) instances are filtered out of the public chooser list.
- **Communities become popular when added** - Communities from this instance are eligible for the Popular feed as soon as they're added. New communities from this instance get `show_popular` set automatically.
- **Posting warning** - A warning displayed to local users when posting to communities on this instance. Shown alongside the community's own posting warning at post-creation time.
- **Notes about this instance (only visible to other admins)** - Internal admin-only notes. Stored on the instance record and never shown to regular users.
- **Inbox** - Overrides the ActivityPub inbox URL for the instance. All outgoing activities addressed to this instance are delivered to this URL instead of the default `/inbox`.

## Contact Instance - /admin/instances, contact

- **Admin** - Which admin of the remote instance to address the message to. Defaults to most recently active one. The choices are the remote instance's admin accounts.
- **Message** - The message body (1–5000 chars) sent to the remote instance's admin. Delivered as an ActivityPub private message to the chosen admin's inbox.

## Create Offline Instance - /admin/instances, create offline

- **Domain (not including https://)** - Registers a known-but-offline instance domain locally so it can be referenced/blocked without federating with it. Creates an instance record for a domain that does not respond, so no federation traffic is attempted with it.

## Users - /admin/users

List of user accounts, with local/remote filter and search:

- **Resend verification email** - Per-user action (`/admin/user/<id>/resend_email`). Re-sends the account confirmation email to the user's address.
- **Reset password** - Per-user action (`/admin/user/<id>/reset_password`). Emails the user a password-reset link (a signed token valid for 20 minutes).
- **Delete user** - Per-user action (`/admin/user/<id>/delete`). Removes the account and its content.

## Add User - /admin/users, add

- **User name** - The new account's username; cannot contain @, cannot clash with an existing user or community. Usernames previously used by a deleted account also cannot be reused.
- **Email address** - The account's email address; must be unique. Checked case-insensitively against existing accounts.
- **Password** / **Repeat password** - Initial password (min 8 chars); common or repeated-character passwords are rejected. "password", "12345678", "1234567890" and single-character-repeated passwords are explicitly rejected.
- **Bio** - The profile bio text. Rendered as markdown on the profile page.
- **Matrix User ID** - Optional Matrix handle shown on the profile. Purely display metadata.
- **Avatar image** / **Top banner image** - Optional profile images. Processed and stored like other uploads.
- **This profile is a bot** - Flags the account as a bot. Bot accounts are labeled as such on their posts.
- **This profile is a reposter** - Flags the account as a reposter bot. Reposter accounts are labeled as such on their posts.
- **Email address is verified** - Marks the email as already verified. Skips the confirmation-email step for this account.
- **Banned** - Creates the account in a banned state. The account exists but cannot log in or act.
- **Subscribe to email newsletter** - Subscribes the account to the newsletter. The account receives newsletters sent from `/admin/newsletter`.
- **Posts by bots** - How to display bot posts: show, hide completely, blur, or make semi-transparent. Per-user display preference for content posted by bot accounts.
- **NSFW posts** / **NSFL posts** - How to display NSFW/NSFL content for this user: show, hide, blur, or semi-transparent. Per-user display preference, defaulting to hide completely.
- **Role** - Account role: User, Staff, or Admin. Determines which admin permissions the account has via the permissions matrix.

## Edit User - /admin/users, edit

- **This profile is a bot** / **Flag their posts as from a bot** - Mark the account as a bot / force the bot label on their posts. Votes from bots are ignored. The override flag forces the label even if the account isn't marked as a bot.
- **This profile is a reposter** / **Flag their posts as from a reposter (bot)** - Mark as a reposter / force the reposter label on their posts. The override flag forces the label even if the account isn't marked as a reposter.
- **Suppress cross-posts** - Hides this user's cross-posts from feeds if the viewer would have seen an alternative elsewhere in their feed. Avoids showing the same content twice.
- **Email address is verified** - Marks the user's email as verified. Lets the account use the site without confirming the email address.
- **Banned** - Bans (or unbans) the account. Banned users cannot log in or perform actions.
- **Ban posts** / **Ban comments** / **Ban votes** - Prevents this user from posting, commenting, or voting respectively. Each restriction is independent and existing content stays visible.
- **Can send PMs** - Allows or blocks the user from sending private messages. When off, the user cannot initiate or send PMs.
- **NSFW posts** / **NSFL posts** - Per-user display mode for NSFW/NSFL content (show, hide, blur, semi-transparent). Overrides the site default for this account.
- **Role** - Changes the account role between User, Staff and Admin. The role's permissions come from the Permissions matrix.
- **Remove avatar** / **Remove banner** - Deletes the user's current avatar or banner image. Falls back to the default images.
- **Notes about this user (only visible to other admins)** - Internal admin-only notes about the user. Stored on the user record and shown only in the admin area.

## Mass Ban - /admin/users, mass ban

- **Users** - Actor IDs of the accounts to ban, one per line or separated by commas/spaces. Parsed into a list of actor IDs which are then banned.
- **Reason** - The ban reason recorded in the modlog. Shown on the banned user's profile and in the modlog entry.
- **Delete all content by these accounts** - Purges all posts and comments by the banned accounts in addition to banning them. Without it, their existing content remains.

## Auto Ban - /admin/users, auto ban

- **Instances to follow** - Instance domains whose ban lists are monitored, one per line. Stored as `auto_ban_instances`; their incoming ban activities are watched.
- **Keywords in ban reason which trigger a local ban** - If a followed instance bans a user with one of these keywords/phrases in the reason, the user is automatically banned locally too. If the list is empty, every ban from a followed instance triggers a local ban.

## Media - /admin/media

List page  of all media files uploaded to users' personal libraries (for use in post/comment bodies):

- **Filter by user** - `?user_id=<id>` shows only that user's files. Query parameter on the media list page.
- **Delete** - `/admin/media/<file_id>/delete` removes a single file. POST-only delete of one media record.
- **Delete everything by this user** - `/admin/media/<user_id>/delete_all` removes all of a user's media. Bulk delete for one user's personal library.

## Registration Applications - /admin/approve_registrations

Only shown when registration mode is RequireApplication. A table of pending registration applications:

- Shows each applicant's **name, email, email-verified status, answer to the application question, IP and country code, source, and similar usernames**. The IP/country and ban-check info comes from the registration-time checks.
- **Search** - Free-text search box. Searches the pending applications table.
- **Approve** - accepts the application. Creates the account and sends the Registration approved email template.
- **Deny** - denies the application. The applicant is not turned into an account.

## Content Moderation - /admin/content

Content needing attention:

- **Approval queue / Trash / Spammy / Deleted** - Selecting which queue to display. The `show` parameter picks the queue: approval queue (held posts), trash, spammy or deleted content.
- **Posts/Comments** - Filter to posts only, comments only, or all. Filters the displayed queue items by content type.
- Per-item moderation actions are available from the list. Approve, delete, restore etc. can be applied to each item from its row.

## Moderation - /admin/reports

List page  of all moderation reports:

- **Search** - Free-text query. Searches report text and reporter/ reported content.
- **Local/Remote** - Filter reports by local or remote content. Separates reports about local users/posts from those about federated content.
- **Report types** - Multi-select filter by report type. Narrows the list to the selected report categories.

## Votes - /admin/votes

Vote-manipulation overview and sub-reports (all list pages, no settings form):

- **Main page** - Overview of key vote-manipulation findings. Aggregates the headline stats from the sub-reports.
- **Votes for no one** - `/admin/votes_for_noone` - accounts that have not cast any votes. Lists registered accounts with zero votes ever.
- **Serial downvoters** - `/admin/serial_downvoters` - accounts that downvote in rapid succession. Flags bursts of downvotes in a short time window.
- **Votes without posting** - `/admin/votes_without_posting` - accounts that vote but never post. Likely sockpuppet/lurker behavior.
- **High posts per day** - `/admin/high_posts_per_day` - accounts posting unusually often. Compares each account's daily post count against the norm.
- **No link diversity** - `/admin/no_link_diversity` - accounts repeatedly posting the same domains. Flags accounts whose posts overwhelmingly share one domain.
- **Old silent voters** - `/admin/old_silent_voters` - communities with lots of voters who never comment or post, generated in the background and emailed to the requesting admin; `/admin/old_silent_voters_weekly` shows the last-week variant inline, grouped by community. The full report runs as a background task because it is expensive.

## Activities - /admin/activities

Table showing ActivityPub activities that have been sent and received:

- **Filters** - All / Failure / Success / Ignored (via `result` parameter), plus direction. Filters the activity table by outcome and by incoming/outgoing direction.
- **View JSON** - `/admin/activity_json/<activity_id>` shows the raw payload of one activity. Only available when ActivityPub JSON logging is enabled.
- **Replay** - `/admin/activity_json/<activity_id>/replay` re-processes an activity (POST). Re-runs the inbox/outbox handler for that activity, useful after fixing a bug.

## Permissions - /admin/permissions

- **Role permission matrix** - Checkboxes assigning each permission to the Staff and/or Admin role. Checked by the `permission_required` decorator on every admin route.

## Modlog - /modlog

Linked from the admin navigation. Read-only log of moderation actions (public visibility depends on the "Show moderation actions publicly" misc setting).

## Other admin actions

- **Purge posts with a blocked image** - `/admin/block_image_purge_posts` deletes all posts containing a given blocked image. Matches posts via `posts_with_blocked_images()`, which compares perceptual hashes with a small Hamming-distance tolerance.
- **Delete actions** - POST-only deletes for communities, topics, emoji, CMS pages and blocked images from their respective list pages. GET requests do not delete; the action must be POSTed.

## Newsletter - /admin/newsletter

- **Subject** - The email subject line. Sent as-is; the sender is `<site name> <MAIL_FROM>`.
- **Body (text)** - Plain-text version of the newsletter body. Used as the text part of each email.
- **Body (html)** - HTML version of the newsletter body. Used as the HTML part of each email.
- **Test mode** - Sends the newsletter only to the admin's own address as a test instead of all subscribers. Recipients are capped at 40,000 verified, non-banned local newsletter subscribers; in test mode the loop stops after one send to the admin.

## CMS Page - /admin/pages, add/edit

- **URL path** - The path the page is served at (e.g. /about-us); a leading slash is added automatically and must be unique. Uniqueness is validated against existing CMS pages on save.
- **Page title** - The page's display title. Shown in the page header and browser title.
- **Content (Markdown)** - The page body, written in markdown and rendered to HTML. Rendered with the same markdown pipeline as posts.

## Emoji - /admin/emoji, add/edit

- **Token or character** - The emoji shortcode or single character (e.g. `:happy:` or 👍). Max 20 chars; used to match the emoji in text.
- **URL** - Image URL the token renders as. The image is displayed inline wherever the token appears.
- **Keywords** - Aliases/keywords that also trigger the emoji. Additional search terms in the emoji picker (max 100 chars).
- **Category** - The emoji picker category. Groups the emoji under a heading in the picker (max 20 chars).

## Emoji Filter - /admin/emoji/filter

- **Filter** - A list (max 1000 chars, one per line) of strings matched against emoji image URLs to block those emoji on the instance. Matching emoji are excluded both from the emoji picker dialog and from the render replacements, so their `:token:` stays as plain text instead of an image in every post and comment - including content from remote instances.

## Add Blocked Image - /admin/blocked_images, add

- **Url** - URL of the image to block (used to compute/verify the hash). Either a URL or a hash is needed to identify the image.
- **Hash** - The 256-character perceptual hash of the image to block. Posts whose image hash differs in fewer than 15 bits are treated as matches.
- **Filename** - Optional original filename, for reference. Purely informational.
- **Note** - Optional internal note about why the image is blocked. Visible only in the admin area.

## Edit Blocked Image - /admin/blocked_images, edit

- **Hash** - The 256-character image hash identifying the blocked image. Required, exactly 256 characters.
- **Filename** - Optional original filename. Purely informational.
- **Note** - Optional internal note about the block. Visible only in the admin area.

# Environment Variables

All variables are loaded from the `.env` file in the project root (see `config.py`, `env.sample` and `INSTALL.md`). 
Copy `env.sample` to `.env` and edit it to suit your server. Each entry lists the type as parsed in `config.py`: `string`, `int`, `float`, or `flag` (a string such as `'1'`/`'true'`/`'True'` interpreted as a boolean; for some flags, like `MAIL_USE_TLS`, the presence of the variable is enough to enable the feature).

## Core

- **SERVER_NAME** (string) - The public domain of the instance (lowercase, e.g. `piefed.social`); used to build URLs and the default `MAIL_FROM` address. Defaults to `localhost`.
- **SECRET_KEY** (string) - Flask session-signing secret; must be set to a random sequence of numbers and letters.
- **DATABASE_URL** (string) - SQLAlchemy connection string for the database, e.g. `postgresql+psycopg2://user:pass@localhost/pyfedi`; falls back to a local sqlite file.
- **JWT_EXPIRY_DAYS** (int) - How many days API JWT tokens remain valid (default 365).
- **HTTP_PROTOCOL** (string) - `https` by default; set to `http` during local development so features work without SSL.
- **FLASK_APP** (string) - Entry point module name (`pyfedi.py`), used by the Flask CLI.
- **FLASK_DEBUG** (string) - Set to `1` to enable the `/dev/tools` debugging page (development only).
- **SHOW_TRANSPARENCY** (flag) - Enables the public `/transparency` page, which lists the instance's administration settings (downvote policy, NSFW/NSFL settings, spam filters, federation mode, default blocks for new accounts) alongside links to what is blocked, hidden or moderated. When unset, `/transparency` returns 404.
- **ENABLE_METRICS** (flag) - Enables the `/metrics` endpoint for Prometheus scraping, exposing HTTP request counts and latencies, site statistics (user/post/comment counts), Celery task states and queue depths, cache Redis key counts, and system load/disk usage. When unset, the metrics blueprint is not registered at all — no request hooks fire and `/metrics` returns 404.
- **METRICS_ALLOWED_IPS** (string) - Comma-separated list of exact IP addresses allowed to access `/metrics` (e.g. `192.168.1.50,10.0.0.5`). When unset or empty, all IPs are allowed. Requests from non-matching IPs receive 404. Uses the same client IP detection as the rest of the app (`CF-Connecting-IP` / `X-Forwarded-For` / `remote_addr`).

## Email

- **MAIL_SERVER** (string) / **MAIL_PORT** (int) / **MAIL_USE_TLS** (flag, presence-based) / **MAIL_USERNAME** (string) / **MAIL_PASSWORD** (string) - SMTP settings for outgoing mail; leave `MAIL_SERVER` empty to send via AWS SES instead. `MAIL_USE_TLS` is enabled by the mere presence of the variable. Test with `/test_email`.
- **MAIL_FROM** (string) - The sender address for outgoing mail; defaults to `noreply@<SERVER_NAME>`.
- **ERRORS_TO** (string) - An email address that receives error reports (only useful with `MAIL_*` set, for debugging).
- **BOUNCE_ADDRESS** (string) / **BOUNCE_HOST** (string) / **BOUNCE_HOST_TYPE** (string) / **BOUNCE_USERNAME** (string) / **BOUNCE_PASSWORD** (string) - IMAP/POP3 mailbox that bounced emails go to; the app reads and deletes everything in it, so use a dedicated inbox.

## Cache, Redis and Celery

- **CACHE_TYPE** (string) - `FileSystemCache` (fine for development) or `RedisCache` (recommended in production).
- **CACHE_DIR** (string) - Directory for the file-system cache, e.g. `/dev/shm/pyfedi`.
- **CACHE_REDIS_URL** (string) - Redis URL for the cache when using `RedisCache` (default db 1); check `/testredis` to verify.
- **CELERY_BROKER_URL** (string) / **RESULT_BACKEND** (string) - Redis URLs for the Celery task queue and results (default db 0).
- **REDIS_MEMORY_LIMIT** (int) - Federation pauses once Redis uses this much memory in bytes (default 200 MB); `-1` disables the check.
- **CELERY_CONCURRENCY** (int) - How many background worker processes to run. These are needed for federation. Defaults to 4. Up to 15 may be needed during busy times.

## Error tracking and geolocation

- **SENTRY_DSN** (string) - Sentry DSN for error monitoring; empty disables it.
- **AWS_REGION** (string) - AWS region used for SES email sending and S3-compatible storage.
- **IPINFO_TOKEN** (string) - API token for the ipinfo.io geolocation service, used to determine visitors' countries.
- **COUNTRY_SOURCE_HEADER** (string) - Name of an HTTP header (e.g. `CF-IPCountry` from Cloudflare) that carries the country code; when set it is used instead of IPInfo.
- **CLOUDFLARE_API_TOKEN** (string) / **CLOUDFLARE_ZONE_ID** (string) - Cloudflare API credentials, e.g. for purging cache or managing DNS.

## Media, uploads and image processing

- **MEDIA_IMAGE_MAX_DIMENSION** (int) - Images are resized so neither side exceeds this many pixels (default 2000).
- **MEDIA_IMAGE_FORMAT** (string) / **MEDIA_IMAGE_QUALITY** (int) - Output format (empty = keep original) and quality for full-size images (default 90).
- **MEDIA_IMAGE_MEDIUM_FORMAT** (string) / **MEDIA_IMAGE_MEDIUM_QUALITY** (int) - Format and quality for medium-sized images (default WEBP 93).
- **MEDIA_IMAGE_THUMBNAIL_FORMAT** (string) / **MEDIA_IMAGE_THUMBNAIL_QUALITY** (int) - Format and quality for thumbnails (default WEBP 93).
- **FILE_UPLOAD_QUOTA** (int) - Per-upload size limit in bytes for images inserted into post/comment bodies (default 50 MB); not applied to image posts.
- **IMAGE_HASHING_ENDPOINT** (string) - URL of an external image-hashing service used for blocked-image detection.
- **CHAN_DETECTION_ENDPOINT** (string) - URL of an external service that detects 4chan-screenshot images (see the chan image filter in Misc settings).

## S3 storage

- **S3_REGION** (string) / **S3_ENDPOINT** (string) / **S3_BUCKET** (string) - Region, endpoint URL (for S3-compatible services) and bucket name for object storage.
- **S3_ACCESS_KEY** (string) / **S3_ACCESS_SECRET** (string) - Credentials for the bucket.
- **S3_PUBLIC_URL** (string) - Public base URL for files served from the bucket.
- **S3_PUBLIC_ACL** (flag) - Whether uploaded objects get a public-read ACL.
- **S3_STORAGE_CLASS** (string) - Optional storage class for uploads (e.g. for archiving old posts).

## Content retention and archiving

- **KEEP_LOCAL_VOTE_DATA_TIME** (int) / **KEEP_REMOTE_VOTE_DATA_TIME** (int) - Months to keep local/remote voting data before deletion; `-1` means never delete (default 6).
- **ARCHIVE_POSTS** (int) - Posts older than this many months get their post+replies rendered to JSON, stored to S3/disk and deleted from the DB; `0` disables.
- **DEFAULT_CONTENT_RETENTION** (int) - Default content retention for remote communities in months (`-1` = forever).
- **BOT_CONTENT_RETENTION** (int) - Months to keep bot content that isn't stickied and has no replies (`-1` = forever, default 6).
- **MICROBLOG_CONTENT_RETENTION** (int) - Months to keep microblog content (`-1` = forever).
- **CONTENT_WARNING** (int) - Global content-warning flag applied to posts.

## Ranking and anti-spam

- **SPICY_UNDER_10** (float) / **SPICY_UNDER_30** (float) / **SPICY_UNDER_60** (float) - Multipliers that amplify the effect of early votes in the "hot" sort's spicy score: the first 10 total votes get the first multiplier, votes up to 30 the second, and so on (all default 1.0, i.e. no amplification).
- **VOTE_QUOTA** (int) - Maximum votes a user can cast per day (default 240).
- **ANOOBIS** (flag) / **ANOOBIS_DIFFICULTY_DESKTOP** (int) / **ANOOBIS_DIFFICULTY_MOBILE** (int) - Enables a proof-of-work challenge for anonymous visitors to make scraping harder, with separate difficulty levels for desktop (default 19) and mobile (default 12). A value of 22 provides a delay of about 5 - 10 seconds.
- **FLAG_THROWAWAY_EMAILS** (flag) - Flags registrations using disposable/throwaway email addresses.
- **ALLOW_AI_CRAWLERS** (flag) - Permits known AI crawler user-agents to access the instance.
- **RSS_FEEDS** (flag) - Allows people to add RSS feeds to communities.

## API, rate limiting and webhooks

- **ENABLE_ALPHA_API** (flag) - Enables the alpha API for mobile apps (set to the string `'true'`).
- **SERVE_API_DOCS** (flag) - Serves the API documentation pages.
- **CORS_ALLOW_ORIGIN** (string) - Allowed origin for API CORS requests; defaults to `*` (any origin), set to a specific domain for security.
- **RATELIMIT_ENABLED** (flag) - Enables rate limiting (default true).
- **SKIP_RATE_LIMIT_IPS** (string) - List of IPs exempt from rate limiting (default `['127.0.0.1']`).
- **ENABLE_WEBHOOK_ROUTE** (flag) - Enables the webhook endpoint (used e.g. by Stripe).
- **PAGE_LENGTH** (int) - Number of items per page in listings (default 100).

## OAuth logins

- **GOOGLE_OAUTH_CLIENT_ID** (string) / **GOOGLE_OAUTH_SECRET** (string) - Google OAuth credentials for "log in with Google".
- **MASTODON_OAUTH_CLIENT_ID** (string) / **MASTODON_OAUTH_SECRET** (string) / **MASTODON_OAUTH_DOMAIN** (string) - Mastodon OAuth credentials and the domain of the Mastodon instance to authenticate against.
- **DISCORD_OAUTH_CLIENT_ID** (string) / **DISCORD_OAUTH_SECRET** (string) - Discord OAuth credentials.

## Payments (Stripe)

- **STRIPE_SECRET_KEY** (string) / **STRIPE_PUBLISHABLE_KEY** (string) - Stripe API keys from the Stripe dashboard.
- **STRIPE_MONTHLY_SMALL** (string) / **STRIPE_MONTHLY_BIG** (string) - Price IDs of the two monthly recurring donation products.
- **STRIPE_MONTHLY_SMALL_TEXT** (string) / **STRIPE_MONTHLY_BIG_TEXT** (string) - Display text for those two donation tiers (e.g. "Pay $5 per month").
- **WEBHOOK_SIGNING_SECRET** (string) - Signing secret of the Stripe webhook that posts to `/stripe_webhook`.

## LDAP

- **LDAP_SERVER** (string) / **LDAP_PORT** (int) / **LDAP_USE_SSL** (flag) / **LDAP_USE_TLS** (flag) / **LDAP_BASE_DN** (string) - Connection settings for the LDAP server.
- **LDAP_WRITE_ENABLE** (flag) / **LDAP_WRITE_BIND_DN** (string) / **LDAP_WRITE_BIND_PASSWORD** (string) / **LDAP_WRITE_USER_FILTER** (string) / **LDAP_WRITE_ATTR_USERNAME** (string) / **LDAP_WRITE_ATTR_EMAIL** (string) / **LDAP_WRITE_ATTR_PASSWORD** (string) - "Write" mode: this instance pushes new account details to the LDAP server so other services can use their instance credentials to log in here.
- **LDAP_READ_ENABLE** (flag) / **LDAP_READ_USER_FILTER** (string) / **LDAP_READ_ATTR_USERNAME** (string) / **LDAP_READ_ATTR_EMAIL** (string) - "Read" mode: this instance authenticates logins against the LDAP server.

## External services

- **NOTIF_SERVER** (string) - URL of the companion piefed-notifs service (see INSTALL.md) for real-time push notifications.
- **TRANSLATE_ENDPOINT** (string) / **TRANSLATE_KEY** (string) - Endpoint and key of a LibreTranslate-compatible service for the post translation feature.
- **DETECT_AI_ENDPOINT** (string) - Endpoint of an AI-content detection service.
- **FULL_AP_CONTEXT** (flag, `'0'`/`'1'`) - When `1`, serves the full ActivityPub context in responses.
- **LOG_ACTIVITYPUB_TO_DB** (flag) / **LOG_ACTIVITYPUB_TO_FILE** (flag) - Log ActivityPub payloads to the database or a file for debugging.

## Database pool

- **DB_POOL_SIZE** (string, numeric) / **DB_MAX_OVERFLOW** (string, numeric) - SQLAlchemy connection pool size and max overflow (defaults 10 and 30); read without an int cast, so supplied as strings.
- **NUM_CPU** (int) - Number of CPUs to use; `0` means auto-detect from the core count.

## Session cookies

- **SESSION_COOKIE_SECURE** (flag) - Marks the session cookie Secure (default on).
- **SESSION_COOKIE_HTTPONLY** (flag) - Marks the session cookie HttpOnly (default on).


