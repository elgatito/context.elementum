# -*- coding: utf-8 -*-

"""
Misc functions for context handlers
"""

import json
import re
import sys
import xbmc
import xbmcaddon
import xbmcgui

try:
    from urllib.parse import urlparse, parse_qs, quote
except ImportError:  # Python 2
    from urlparse import urlparse, parse_qs
    from urllib import quote

from elementum.logger import log

ADDON = xbmcaddon.Addon()

PLUGIN = "plugin://plugin.video.elementum/"

# Addresses of Elementum for the TMDB IDs that getTMDBIds returns
PATHS = {
    'movie': "movie/%s",
    'tvshow': "show/%s",
    'season': "show/%s/season/%s",
    'episode': "show/%s/season/%s/episode/%s",
}
# The settings of Elementum tell whether these ask for a torrent, a season always does
PLAY_PATHS = {
    'movie': "library/movie/play/%s",
    'season': "show/%s/season/%s/links",
    'episode': "library/show/play/%s/%s/%s",
}

# Some builds have a name first, like "SPMC-17.6"
build_version = re.search(r'\d+', xbmc.getInfoLabel("System.BuildVersion"))
kodi_version = int(build_version.group()) if build_version else 0


def doAssign():
    mediatype = getMediaType()

    path = getPath()

    use_elementum_path = False

    tmdbID = getUniqueID('tmdb')

    if tmdbID == "":
        if path.startswith("plugin://plugin.video.elementum"):
            log.debug("Using approach for old version of plugin.video.elementum")
            use_elementum_path = True
            tmdbID = getTMDBidFromElementumPath(path)
            if not tmdbID:
                log.error("Could not get tmdbID for %s" % path)
                return

            if mediatype == 'season':
                season_number = getSeasonNumberFromElementumPath(path)
                if not season_number:
                    log.error("Could not get season_number for %s" % path)
                    return

            if mediatype == 'episode':
                season_number = getSeasonNumberFromElementumPath(path)
                episode_number = getEpisodeNumberFromElementumPath(path)
                if not season_number or not episode_number:
                    log.error("Could not get season_number or episode_number for %s" % path)
                    return
        else:
            dbid = getDbId()
            if not dbid:
                log.error("Could not find Kodi library ID")
                xbmcgui.Dialog().notification(ADDON.getLocalizedString(32007), ADDON.getLocalizedString(32016), xbmcgui.NOTIFICATION_WARNING, 3000)
                return
    else:
        # Elementum uses TMDB ID of the season/episode for the  season/episode, so we can use it directly.
        # But some addons (like new versions of TMDB Helper) use TMDB ID of the show for the season/episode.
        # Thus, if they have generic "tvshow.tmdb" field - then we use it in conjunction with season/episode number,
        # and then we get specific season's/episode's TMDB ID in golang part (by making extra API call).
        tvshow_tmdb = getUniqueID('tvshow.tmdb')
        if tvshow_tmdb:
            log.debug("Using approach with 'tvshow.tmdb' field")
            use_elementum_path = True
            tmdbID = tvshow_tmdb

            if mediatype == 'season':
                season_number = xbmc.getInfoLabel('ListItem.Season')
                if not season_number:
                    log.error("Could not get season_number for %s" % path)
                    return

            if mediatype == 'episode':
                season_number = xbmc.getInfoLabel('ListItem.Season')
                episode_number = xbmc.getInfoLabel('ListItem.Episode')
                if not season_number or not episode_number:
                    log.error("Could not get season_number or episode_number for %s" % path)
                    return

    # we also can use plugin://plugin.video.elementum/torrents/
    file = xbmcgui.Dialog().browseSingle(1, ADDON.getLocalizedString(32010), 'files', '', False, False, 'plugin://plugin.video.elementum/history/')

    if not file or file == 'plugin://plugin.video.elementum/history/':
        log.info("User did not select a torrent.")
        return

    try:
        parsed_url = urlparse(file)
        params = parse_qs(parsed_url.query)
        if 'infohash' in params:
            torrentid = params['infohash'][0]
        else:
            torrentid = params['resume'][0]
    except Exception as e:
        log.error("Could not get torrent info for %s: %s" % (file, e))
        xbmcgui.Dialog().notification(ADDON.getLocalizedString(32007), ADDON.getLocalizedString(32015), xbmcgui.NOTIFICATION_WARNING, 3000)
        return

    if use_elementum_path:
        if mediatype == 'movie':
            url = "plugin://plugin.video.elementum/context/torrents/assign/%s/tmdb/%s/%s" % (torrentid, mediatype, tmdbID)
        elif mediatype == 'season':
            url = "plugin://plugin.video.elementum/context/torrents/assign/%s/tmdb/show/%s/%s/%s" % (torrentid, tmdbID, mediatype, season_number)
        elif mediatype == 'episode':
            url = "plugin://plugin.video.elementum/context/torrents/assign/%s/tmdb/show/%s/season/%s/%s/%s" % (torrentid, tmdbID, season_number, mediatype, episode_number)
        log.info("Assigning torrent %s for: TMDBID=%s, MediaType=%s" % (torrentid, tmdbID, mediatype))
    else:
        if tmdbID != "":
            url = "plugin://plugin.video.elementum/torrents/assign/%s/%s" % (torrentid, tmdbID)
            log.info("Assigning torrent %s for: TMDBID=%s, MediaType=%s" % (torrentid, tmdbID, mediatype))
        else:
            url = "plugin://plugin.video.elementum/context/torrents/assign/%s/kodi/%s/%s" % (torrentid, mediatype, dbid)
            log.info("Assigning torrent %s for: DBID=%s, MediaType=%s" % (torrentid, dbid, mediatype))

    xbmcgui.Dialog().notification(ADDON.getLocalizedString(32010), sys.listitem.getLabel(), xbmcgui.NOTIFICATION_INFO, 3000)

    log.info("Starting Elementum with: %s" % url)

    xbmc.executebuiltin('RunPlugin(%s)' % url)


def doPlayDownload(action, is_custom=False):
    dbid = getDbId()
    mediatype = getMediaType()

    use_elementum_path = False
    path = getPath()
    # A show in the lists of Elementum has the path of its seasons, which cannot be played
    if path.startswith("plugin://plugin.video.elementum") and mediatype != 'tvshow':
        use_elementum_path = True

    if action == "play":
        label = 32009
        title = "Playing"
    else:
        label = 32013
        title = "Downloading"

    if is_custom:
        custom_token = "?custom=1"
    else:
        custom_token = ""

    xbmcgui.Dialog().notification(ADDON.getLocalizedString(label), sys.listitem.getLabel(), xbmcgui.NOTIFICATION_INFO, 3000)

    ids = getTMDBIds(mediatype)
    if use_elementum_path:
        log.info("%s elementum item: path=%s, MediaType=%s" % (title, path, mediatype))
        if mediatype == 'season':
            url = re.sub(r'/(episodes)(/?[^/]*)$', (r'/links' if action == "play" else r'/download') + r'\g<2>', path, count=1)
        elif action == "play":
            url = path
        else:
            url = re.sub(r'/(play|links)(/?[^/]*)$', r'/download\g<2>', path, count=1)
    elif dbid:
        log.info("%s library item: DBID=%s, MediaType=%s, path=%s" % (title, dbid, mediatype, path))
        url = PLUGIN + "context/media/%s/%s/%s" % (mediatype, dbid, action)
    elif ids and mediatype in PLAY_PATHS:
        log.info("%s item with TMDB IDs: %s, MediaType=%s, path=%s" % (title, ids, mediatype, path))
        url = PLUGIN + (PLAY_PATHS[mediatype] if action == "play" else PATHS[mediatype] + "/download") % ids
    else:
        query = getSearchQuery(mediatype)
        log.info("%s unknown item: MediaType=%s, path=%s, query=%s" % (title, mediatype, path, query))
        # Elementum finds no address for a "/" in the query, also when it is encoded
        url = PLUGIN + "context/media/query/%s/%s" % (quote(query.replace('/', ' ')), action)
    url = url + custom_token

    log.info("Starting Elementum with: %s" % url)
    if action == "play":
        xbmc.Player().play(url)
    else:
        # Download does not start playback, so Player().play() would end with "Playback failed"
        xbmc.executebuiltin('RunPlugin(%s)' % url)


def doLibraryAction(action):
    dbid = getDbId()
    tmdbID = getUniqueID('tmdb')
    mediatype = getMediaType()

    if not tmdbID and not dbid:
        log.error("Could not find Kodi library ID or TMDB ID")
        xbmcgui.Dialog().notification(ADDON.getLocalizedString(32007), ADDON.getLocalizedString(32016), xbmcgui.NOTIFICATION_WARNING, 3000)
        return

    heading = ADDON.getLocalizedString(32017) if action == "remove" else "Unsupported action"
    xbmcgui.Dialog().notification(heading, sys.listitem.getLabel(), xbmcgui.NOTIFICATION_INFO, 3000)

    log.info("%s library item: DBID=%s, MediaType=%s" % (action, dbid, mediatype))

    if tmdbID != "":
        url = "plugin://plugin.video.elementum/library/%s/%s/%s" % (mediatype, action, tmdbID)
    else:
        url = "plugin://plugin.video.elementum/context/library/%s/%s/%s" % (mediatype, dbid, action)
    url = url.replace("/tvshow", "/show")
    log.info("Starting Elementum with: %s" % url)
    xbmc.executebuiltin('RunPlugin(%s)' % url)


def doTraktAction(action):
    dbid = getDbId()
    mediatype = getMediaType()

    if action == "watched":
        heading = ADDON.getLocalizedString(32018)
    elif action == "unwatched":
        heading = ADDON.getLocalizedString(32019)
    else:
        heading = "Unsupported action"

    ids = getTMDBIds(mediatype)
    if dbid:
        url = PLUGIN + "context/media/%s/%s/%s" % (mediatype, dbid, action)
    elif ids:
        url = PLUGIN + PATHS[mediatype] % ids + "/" + action
    else:
        log.error("Could not find TMDB id for %s" % sys.listitem.getLabel())
        xbmcgui.Dialog().notification(ADDON.getLocalizedString(32007), ADDON.getLocalizedString(32014), xbmcgui.NOTIFICATION_WARNING, 3000)
        return

    xbmcgui.Dialog().notification(heading, sys.listitem.getLabel(), xbmcgui.NOTIFICATION_INFO, 3000)
    log.info("Make %s: DBID=%s, TMDB=%s, MediaType=%s" % (action, dbid, ids, mediatype))
    log.info("Starting Elementum with: %s" % url)
    xbmc.executebuiltin('RunPlugin(%s)' % url)


def getPath():
    try:
        return sys.listitem.getfilename()
    except AttributeError:
        return sys.listitem.getPath()


def getUniqueID(name):
    try:
        return sys.listitem.getUniqueID(name) if kodi_version < 20 else sys.listitem.getVideoInfoTag().getUniqueID(name)
    except AttributeError:
        return ""


def isFocused():
    """Labels of ListItem are those of the focused item, which can be another one than that of the menu."""
    return xbmc.getInfoLabel('ListItem.Label') == sys.listitem.getLabel()


def getDbId():
    """ID in the library of Kodi, empty for an item that is not there."""
    dbid = xbmc.getInfoLabel('ListItem.DBID')
    return dbid if isFocused() and dbid.isdigit() else ""


def getTMDBIds(mediatype):
    """Values for PATHS, None for an item without the IDs."""
    if mediatype in ('movie', 'tvshow'):
        ids = (getUniqueID('tmdb'),)
    elif mediatype in ('season', 'episode'):
        # Elementum has the ID of the show in a property, TMDB Helper in "tvshow.tmdb"
        showID = getUniqueID('tvshow.tmdb') or xbmc.getInfoLabel('ListItem.Property(ShowTMDBId)')
        ids = (showID, xbmc.getInfoLabel('ListItem.Season'))
        if mediatype == 'episode':
            ids += (xbmc.getInfoLabel('ListItem.Episode'),)
    else:
        return None
    return ids if all(i.isdigit() for i in ids) else None


def getSearchQuery(mediatype):
    """Title of the item, with its year or its season and episode when they are known."""
    label = sys.listitem.getLabel()
    if not isFocused():
        return label

    show = xbmc.getInfoLabel('ListItem.TVShowTitle')
    season = xbmc.getInfoLabel('ListItem.Season')
    episode = xbmc.getInfoLabel('ListItem.Episode')
    if mediatype in ('season', 'episode') and show and season:
        query = "%s S%s" % (show, season.zfill(2))
        # For a season this label is the number of its episodes
        return query + "E%s" % episode.zfill(2) if mediatype == 'episode' and episode else query

    title = xbmc.getInfoLabel('ListItem.Title')
    year = xbmc.getInfoLabel('ListItem.Year')
    return "%s (%s)" % (title, year) if title and year else label


def getMediaType():
    if xbmc.getInfoLabel('ListItem.DBTYPE'):
        # Seasons and calls from library will work
        return xbmc.getInfoLabel('ListItem.DBTYPE')
    elif kodi_version >= 17:
        # Will work on Kodi 17 and further
        return sys.listitem.getVideoInfoTag().getMediaType()
    else:
        # No other way, we query Kodi for information
        dbid = getDbId()

        if dbid:
            response = getJSONResponse('{"jsonrpc": "2.0", "method": "VideoLibrary.GetMovieDetails", "params": { "movieid": %s }, "id": "0"}' % dbid)
            if 'error' not in response:
                return 'movie'

            response = getJSONResponse('{"jsonrpc": "2.0", "method": "VideoLibrary.GetEpisodeDetails", "params": { "episodeid": %s }, "id": "0"}' % dbid)
            if 'error' not in response:
                return 'episode'

            response = getJSONResponse('{"jsonrpc": "2.0", "method": "VideoLibrary.GetSeasonDetails", "params": { "seasonid": %s }, "id": "0"}' % dbid)
            if 'error' not in response:
                return 'season'

        return None


def getJSONResponse(message):
    return json.loads(xbmc.executeJSONRPC(message))


def getTMDBidFromElementumPath(path):
    """plugin://plugin.video.elementum/movie/628/links/Interview%20with%20the%20Vampire%20%281994%29"""
    result = re.search(r'plugin://plugin.video.elementum/[^/]+/(\d+)/.*', path)
    if result:
        tmdbID = result.group(1)
        return tmdbID
    else:
        log.error("Could not find TMDB id for %s" % path)
        xbmcgui.Dialog().notification(ADDON.getLocalizedString(32007), ADDON.getLocalizedString(32014), xbmcgui.NOTIFICATION_WARNING, 3000)
        return ""


def getSeasonNumberFromElementumPath(path):
    """plugin://plugin.video.elementum/show/1622/season/15/episodes"""
    season_number = xbmc.getInfoLabel('ListItem.Season')
    if season_number:
        return season_number
    else:
        result = re.search(r'plugin://plugin.video.elementum/[^/]+/\d+/season/(\d+)/.*', path)
        if result:
            season_number = result.group(1)
            return season_number
        else:
            log.error("Could not find season number for %s" % path)
            xbmcgui.Dialog().notification(ADDON.getLocalizedString(32007), ADDON.getLocalizedString(32014), xbmcgui.NOTIFICATION_WARNING, 3000)
            return ""


def getEpisodeNumberFromElementumPath(path):
    """plugin://plugin.video.elementum/show/1622/season/15/episode/1/links/Supernatural%20S15E01"""
    episode_number = xbmc.getInfoLabel('ListItem.Episode')
    if episode_number:
        return episode_number
    else:
        result = re.search(r'plugin://plugin.video.elementum/[^/]+/\d+/season/\d+/episode/(\d+)/.*', path)
        if result:
            episode_number = result.group(1)
            return episode_number
        else:
            log.error("Could not find episode number for %s" % path)
            xbmcgui.Dialog().notification(ADDON.getLocalizedString(32007), ADDON.getLocalizedString(32014), xbmcgui.NOTIFICATION_WARNING, 3000)
            return ""
