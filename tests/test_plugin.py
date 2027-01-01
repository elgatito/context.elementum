# -*- coding: utf-8 -*-

"""Runs the handlers with a fake Kodi and checks which address of Elementum they start."""

import importlib
import os
import sys
import types
import unittest

ELEMENTUM = 'plugin://plugin.video.elementum/'
HELPER = 'plugin://plugin.video.themoviedb.helper/?info=x'
HASH = 'a' * 40

labels, started, notified = {}, [], []


class Fake(object):
    """Has the given attributes, and any other method that does nothing."""

    def __init__(self, **attributes):
        self.__dict__.update(attributes)

    def __getattr__(self, name):
        return lambda *args: None


def module(name, **attributes):
    sys.modules[name] = types.ModuleType(name)
    sys.modules[name].__dict__.update(attributes)


module('xbmc', getInfoLabel=lambda name: labels.get(name.lower(), ''), executebuiltin=started.append,
       Player=lambda: Fake(play=lambda url: started.append('play(%s)' % url)))
module('xbmcaddon', Addon=lambda: Fake(getLocalizedString=lambda id: id))
module('xbmcgui', NOTIFICATION_INFO='info', NOTIFICATION_WARNING='warning', Dialog=lambda: Fake(
    notification=lambda heading, message, *args: notified.append(message),
    browseSingle=lambda *args: ELEMENTUM + 'history?infohash=' + HASH))
module('elementum')
module('elementum.logger', log=Fake())
BUILD = {'system.buildversion': '21.2 (21.2.0) Git:20250112'}
labels.update(BUILD)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plugin  # noqa: E402

MOVIE = {'dbtype': 'movie', 'title': 'Face/Off', 'year': '1997'}
SEASON = {'dbtype': 'season', 'tvshowtitle': 'Lost', 'season': '1', 'episode': '25'}  # the number of its episodes
EPISODE = {'dbtype': 'episode', 'tvshowtitle': 'Lost', 'season': '1', 'episode': '2'}
SHOW = {'dbtype': 'tvshow', 'dbid': '5'}
PROPERTY = {'property(showtmdbid)': '4607'}


class AddressTest(unittest.TestCase):
    def start(self, handler, item, path=HELPER, ids={}, label='Label'):
        del started[:], notified[:]
        labels.clear()
        labels.update({'listitem.' + k: v for k, v in item.items()}, **dict(BUILD, **{'listitem.label': 'Label'}))
        tag = Fake(getUniqueID=lambda name: ids.get(name, ''))
        sys.listitem = Fake(getLabel=lambda: label, getfilename=lambda: path, getVideoInfoTag=lambda: tag)
        handler()
        return started[0].replace(ELEMENTUM, '') if started else None

    def check(self, handler, *cases):
        for expected, item, options in cases:
            self.assertEqual(self.start(handler, item, **options), expected)

    def test_play(self):
        show = {'ids': {'tmdb': '4607', 'tvshow.tmdb': '4607'}}
        self.check(
            lambda: plugin.doPlayDownload('play'),
            ('play(movie/754/links/Face)', MOVIE, {'path': ELEMENTUM + 'movie/754/links/Face'}),
            ('play(show/4607/season/1/links)', SEASON, {'path': ELEMENTUM + 'show/4607/season/1/episodes'}),
            ('play(context/media/movie/5/play)', dict(MOVIE, dbid='5'), {'path': '/films/a.strm'}),
            ('play(context/media/tvshow/5/play)', SHOW, {'path': ELEMENTUM + 'show/4607/seasons'}),
            ('play(library/movie/play/754)', MOVIE, {'ids': {'tmdb': '754'}}),
            ('play(show/4607/season/1/links)', SEASON, show),
            ('play(library/show/play/4607/1/2)', EPISODE, show),
            ('play(context/media/query/Face%20Off%20%281997%29/play)', MOVIE, {}),
            ('play(context/media/query/Lost%20S01/play)', SEASON, {}),
            ('play(context/media/query/Lost%20S01E02/play)', EPISODE, {'ids': {'tmdb': '1'}}),  # of the episode
            ('play(context/media/query/Other/play)', dict(MOVIE, dbid='5'), {'label': 'Other'}),  # another one is focused
        )

    def test_download(self):
        self.check(
            lambda: plugin.doPlayDownload('download', True),
            ('RunPlugin(movie/754/download/Face?custom=1)', MOVIE, {'path': ELEMENTUM + 'movie/754/play/Face'}),
            ('RunPlugin(show/4607/season/1/download?custom=1)', SEASON, {'path': ELEMENTUM + 'show/4607/season/1/episodes'}),
            ('RunPlugin(show/4607/season/1/episode/2/download?custom=1)', EPISODE, {'ids': {'tvshow.tmdb': '4607'}}),
            ('RunPlugin(context/media/query/Lost%20S01E02/download?custom=1)', EPISODE, {}),
        )

    def test_watched(self):
        self.check(
            lambda: plugin.doTraktAction('watched'),
            ('RunPlugin(context/media/tvshow/5/watched)', SHOW, {}),
            ('RunPlugin(movie/754/watched)', MOVIE, {'ids': {'tmdb': '754'}}),
            ('RunPlugin(show/4607/season/1/watched)', dict(SEASON, **PROPERTY), {}),
            ('RunPlugin(show/4607/season/1/episode/2/watched)', EPISODE, {'ids': {'tvshow.tmdb': '4607'}}),
            (None, EPISODE, {'ids': {'tmdb': '1'}}),
        )
        self.assertEqual(notified, [32014])

    def test_remove(self):
        self.check(
            lambda: plugin.doLibraryAction('remove'),
            ('RunPlugin(library/show/remove/4607)', SHOW, {'ids': {'tmdb': '4607'}}),
            ('RunPlugin(context/library/show/5/remove)', SHOW, {}),
            (None, MOVIE, {}),
        )
        self.assertEqual(notified, [32016])

    def test_assign(self):
        self.check(
            plugin.doAssign,
            ('RunPlugin(torrents/assign/%s/754)' % HASH, MOVIE, {'ids': {'tmdb': '754'}}),
            ('RunPlugin(context/torrents/assign/%s/tmdb/show/4607/season/1/episode/2)' % HASH, EPISODE, {'ids': {'tmdb': '1', 'tvshow.tmdb': '4607'}}),
            ('RunPlugin(context/torrents/assign/%s/kodi/movie/5)' % HASH, dict(MOVIE, dbid='5'), {}),
            (None, MOVIE, {}),
        )

    def test_kodi_version(self):
        for build, expected in (('21.2 (21.2.0)', 21), ('22.0-BETA1 (21.90.801)', 22), ('SPMC-17.6 (17.6.0)', 17), ('', 0)):
            labels['system.buildversion'] = build
            self.assertEqual(importlib.reload(plugin).kodi_version, expected)
        labels.update(BUILD)
        importlib.reload(plugin)


if __name__ == '__main__':
    unittest.main()
