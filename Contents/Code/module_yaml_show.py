# -*- coding: utf-8 -*-
import os, unicodedata, time, urllib2, re
from .agent_base import PutRequest, get_sort_key
from .module_ktv import KTV_SHOW_HAS_ART
from .module_yaml_base import ModuleYamlBase

Log = Log # type: Framework.api.logkit.LogKit
Datetime = Datetime # Framework.api.utilkit.DatetimeKit
MetadataSearchResult = MetadataSearchResult # type: Framework.objects.MetadataSearchResult
parallelize = parallelize # Framework.api.threadkit._parallelize_decorator
task = task # Framework.api.threadkit._task_decorator
JSON = JSON # type: Framework.api.parsekit.JSONKit
String = String # type: Framework.api.utilkit.StringKit


class ModuleYamlShow(ModuleYamlBase):
    module_name = 'yaml_show'

    def search(self, results, media, lang, manual, **kwargs):
        try:
            filepath = self.get_yaml_filepath(media, 'show')
            Log('YAML : %s', filepath)
            if filepath['show'] is None:
                return False
            data = self.yaml_load(filepath['show'])
            #Log(self.d(data))
            is_primary = self.get(data, 'primary', 'false')
            if not manual and is_primary != 'true':
                return False
            timestamp = int(time.time())
            posters = self.get_media_list(data, 'posters')
            thumb = posters[0]['url'] if posters else ''
            code = self.get(data, 'code', 'YS%s' % timestamp)
            if not code.startswith('YS'):
                code = 'YS%s' % code
            title_name = self.get(data, 'title', None)
            if not title_name:
                title_name = self.get(data, 'original_title', None)
            if not title_name:
                title_name = getattr(media, 'title', None) or (u'제목 - %s' % timestamp)

            year_val = self.get(data, 'year', '')
            if not year_val:
                avail = self.get(data, 'originally_available_at', '')
                if avail and len(str(avail)) >= 4 and str(avail)[:4].isdigit():
                    year_val = str(avail)[:4]

            score_val = 150 if manual else 100
            meta = MetadataSearchResult(
                id=code,
                name=title_name,
                year=year_val,
                score=score_val,
                thumb=thumb,
                lang=lang
            )
            summary = self.get(data, 'summary', '')
            meta.summary = summary
            results.Append(meta)
            return True
        except Exception as exception:
            Log.Exception(str(exception))
        return False






    # 다른 모듈에서 처리한 이후 있는 값들만 덮어씌움.
    def update(self, metadata, media, lang, is_primary=True):
        try:
            filepath_list = self.get_yaml_filepath(media, 'show')
            Log('YAML show : %s', filepath_list)
            # Y 면 기본적으로 어느정도 세팅한다... YD만 하지 말고
            # 니미 너무 오래걸린다. -> show.yaml에 정보가 완비되어 있으므로 불필요한 동기 API 호출 비활성화 (20분 병목 해소)
            if False and is_primary and metadata.id.startswith('Y'):
                metadata.title = media.title
                index_list = [index for index in media.seasons]
                index_list = sorted(index_list)
                for media_season_index in index_list:
                    for media_episode_index in media.seasons[media_season_index].episodes:
                        episode_meta = metadata.seasons[media_season_index].episodes[media_episode_index]
                        epi_media_id = media.seasons[media_season_index].episodes[media_episode_index].id
                        epi_media = self.my_JSON_ObjectFromURL('http://127.0.0.1:32400/library/metadata/%s' % epi_media_id)
                        #Log(self.d(epi_media))
                        filename = epi_media['MediaContainer']['Metadata'][0]['Media'][0]['Part'][0]['file']
                        episode_meta.title = os.path.splitext(os.path.basename(filename))[0]

            if filepath_list == None or (filepath_list['show'] is None and len(filepath_list['seasons'])  == 0):
                #if metadata.id.startswith('YD'):
                return False

            data = {}
            try:
                if filepath_list['show'] is not None:
                    data = self.yaml_load(filepath_list['show'])
            except Exception as exception:
                Log.Exception(str(exception))
            finally:
                if 'seasons' not in data:
                    data['seasons'] = {}
            if type(data['seasons']) == type([]):
                to_dict = {}
                for season in data['seasons']:
                    try:
                        if str(season['index']) not in to_dict:
                            to_dict[str(season['index'])] = season
                    except Exception:
                        pass
                data['seasons'] = to_dict


            for season_yamlpath in filepath_list['seasons']:
                try:
                    tmp = self.yaml_load(season_yamlpath)
                    #data['seasons'].append(tmp)
                    if 'index' in tmp:
                        data['seasons'][str(tmp['index'])] = tmp
                except Exception as exception:
                    Log.Exception(str(exception))

            # episodes to dict
            for season_index, season in data['seasons'].items():
                if 'episodes' in season and type(season['episodes']) == type([]):
                    to_dict = {}
                    for episode in season['episodes']:
                        try:
                            if str(episode['index']) not in to_dict:
                                to_dict[str(episode['index'])] = episode
                        except Exception:
                            pass
                    season['episodes'] = to_dict

            #Log(self.d(data))

            if is_primary:
                metadata.title = self.get(data, 'title', media.title)
                metadata.original_title = self.get(data, 'original_title', metadata.title)
                metadata.title_sort = unicodedata.normalize('NFKD', self.get(data, 'title_sort', metadata.title))
                originally_available_at = self.get(data, 'originally_available_at', None)
                try:
                    if originally_available_at:
                        metadata.originally_available_at = Datetime.ParseDate(originally_available_at).date()
                except Exception as e:
                    Log.Error(str(e))
            else:
                self.set_data(metadata, data, 'title', is_primary)
                self.set_data(metadata, data, 'original_title', is_primary)
                self.set_data(metadata, data, 'title_sort', is_primary)
                self.set_data(metadata, data, 'originally_available_at', is_primary)


            self.set_data(metadata, data, 'studio', is_primary)
            self.set_data(metadata, data, 'content_rating', is_primary)
            self.set_data(metadata, data, 'summary', is_primary)
            self.set_data(metadata, data, 'rating', is_primary)

            self.set_data_list(metadata, data, 'genres', is_primary)
            self.set_data_list(metadata, data, 'collections', is_primary)

            self.set_data_person(metadata, data, 'roles', is_primary)

            self.set_data_media(metadata, data, 'posters', is_primary)
            self.set_data_media(metadata, data, 'art', is_primary)
            self.set_data_media(metadata, data, 'themes', is_primary)
            self.set_data_extras(metadata, data, 'extras', is_primary)

            index_list = [index for index in media.seasons]
            index_list = sorted(index_list)

            # 2026-12-02 ggulamtggul: (시즌, 회차, url, preview) - 쇼 배경 대체용
            yaml_episode_thumbs = []

            @parallelize
            def UpdateSeasons():
                for media_season_index in index_list:
                    Log('media_season_index is %s', media_season_index)
                    #Log('media_season_index is %s', type(media_season_index))
                    metadata_season = metadata.seasons[media_season_index]

                    data_season = None
                    s_str = str(media_season_index)
                    if s_str in data['seasons']:
                        data_season = data['seasons'][s_str]
                    elif len(s_str) >= 5 and s_str.isdigit():
                        # KTV 스캐너: YYYYSS 형태 (예: 201904 -> 시즌 4)
                        clean_season = str(int(s_str[4:]))
                        if clean_season in data['seasons']:
                            data_season = data['seasons'][clean_season]

                    # YAML에 시즌이 1개만 정의되어 있고 미디어도 단일 시즌(스페셜 제외)일 때만 fallback 매칭.
                    # 다시즌 쇼에 적용하면 모든 시즌에 같은 시즌 정보가 들어간다
                    media_season_count = len([x for x in media.seasons if str(x) not in ('0', '00')])
                    if data_season is None and len(data['seasons']) == 1 and media_season_count == 1 and s_str not in ('0', '00'):
                        data_season = list(data['seasons'].values())[0]

                    if data_season is None:
                        continue

                    @task
                    def UpdateSeason(metadata=metadata, data=data, media=media, metadata_season=metadata_season, media_season_index=media_season_index, is_primary=is_primary, data_season=data_season):
                        value = self.get(data_season, 'title', None)
                        if value is not None:
                            #metadata_season.title = value
                            self.set_season_info_by_web(media, media_season_index,  title=value)

                        value = self.get(data_season, 'summary', None)
                        if value is not None:
                            #metadata_season.summary = value
                            self.set_season_info_by_web(media, media_season_index, summary=value)

                        self.set_data_media(metadata_season, data_season, 'posters', is_primary)
                        self.set_data_media(metadata_season, data_season, 'art', is_primary)
                        self.set_data_extras(metadata_season, data_season, 'extras', is_primary)

                        if 'episodes' not in data_season:
                            return

                        # 방영일(YYYY-MM-DD) 매핑 테이블 구성
                        episodes_by_date = {}
                        for ep_idx, ep_val in data_season['episodes'].items():
                            air_date = ep_val.get('originally_available_at')
                            if air_date:
                                episodes_by_date[str(air_date)[:10]] = ep_val

                        for media_episode_index in media.seasons[media_season_index].episodes:
                            metadata_episode = metadata.seasons[media_season_index].episodes[media_episode_index]
                            media_episode = media.seasons[media_season_index].episodes[media_episode_index]

                            data_episode = None
                            ep_str = str(media_episode_index)
                            if ep_str in data_season['episodes']:
                                data_episode = data_season['episodes'][ep_str]

                            # 인덱스로 일치하지 않는 경우: 방영일로 매칭 시도
                            if data_episode is None:
                                # 1. metadata에 이미 방영일이 있는 경우 (KTV 등에서 먼저 설정된 경우)
                                if hasattr(metadata_episode, 'originally_available_at') and metadata_episode.originally_available_at:
                                    # datetime이면 시각이 붙으므로 날짜 부분만 쓴다
                                    date_key = str(metadata_episode.originally_available_at)[:10]
                                    if date_key in episodes_by_date:
                                        data_episode = episodes_by_date[date_key]

                                # 2. 파일명에서 날짜 추출 (YYMMDD or YYYYMMDD)
                                if data_episode is None:
                                    try:
                                        parts = getattr(media_episode, 'all_parts', None)
                                        if parts and callable(parts):
                                            part_list = parts()
                                            if part_list:
                                                filename = os.path.basename(part_list[0].file)
                                                # 8자리를 먼저 본다. 6자리 우선이면 20261115에서 202611만 잡힌다
                                                m = re.search(r'(?<!\d)(\d{8}|\d{6})(?!\d)', filename)
                                                if m:
                                                    d_str = m.group(1)
                                                    if len(d_str) == 6:
                                                        formatted_date = '20%s-%s-%s' % (d_str[0:2], d_str[2:4], d_str[4:6])
                                                    else:
                                                        formatted_date = '%s-%s-%s' % (d_str[0:4], d_str[4:6], d_str[6:8])
                                                    if formatted_date in episodes_by_date:
                                                        data_episode = episodes_by_date[formatted_date]
                                    except Exception as ep_err:
                                        Log.Debug('Episode date matching err: %s', str(ep_err))

                            if data_episode is None:
                                continue

                            #Log(self.d(data_episode))

                            self.set_data(metadata_episode, data_episode, 'title', is_primary)
                            self.set_data(metadata_episode, data_episode, 'summary', is_primary)
                            self.set_data(metadata_episode, data_episode, 'originally_available_at', is_primary)

                            self.set_data_person(metadata_episode, data, 'writers', is_primary)
                            self.set_data_person(metadata_episode, data, 'directors', is_primary)
                            self.set_data_extras(metadata_episode, data_episode, 'extras', is_primary)
                            self.set_data_media(metadata_episode, data_episode, 'thumbs', is_primary)
                            try:
                                thumbs = self.get_media_list(data_episode, 'thumbs')
                                if thumbs:
                                    url = thumbs[0].get('url') or thumbs[0].get('thumb')
                                    if url and not url.startswith('http'):
                                        url = Prefs['server'].rstrip('/') + '/' + url.lstrip('/')
                                    if url:
                                        yaml_episode_thumbs.append((get_sort_key(media_season_index), get_sort_key(media_episode_index), url, thumbs[0].get('thumb')))
                            except Exception:
                                Log.Exception('')

            # 2026-12-02 ggulamtggul: KTV도 YAML도 쇼 배경을 주지 않았으면 가장 최근 회차 장면을 배경으로
            ktv_had_art = KTV_SHOW_HAS_ART.pop(media.id, True)
            if not is_primary and not ktv_had_art and not self.get_media_list(data, 'art') and yaml_episode_thumbs:
                try:
                    s_key, e_key, fallback_url, fallback_preview = max(yaml_episode_thumbs, key=lambda x: (x[0], x[1]))
                    self.set_http_data(fallback_url, metadata.art, set(), preview=fallback_preview)
                    Log.Debug("[%s] yaml landscape fallback from episode thumb: %s", media.id, fallback_url)
                except Exception:
                    Log.Exception("[%s] yaml landscape fallback failed", media.id)
        except Exception as e:
            Log.Exception('')



    def set_season_info_by_web(self, media, media_season_index, title=None, summary=None):
        if title and summary:
            return
        url = 'http://127.0.0.1:32400/library/metadata/%s' % media.id
        data = JSON.ObjectFromURL(url)
        section_id = data['MediaContainer']['librarySectionID']
        #token = Request.Headers['X-Plex-Token']
        token = self.get_token()
        media_season_id = media.seasons[media_season_index].id

        url = 'http://127.0.0.1:32400/library/sections/%s/all?type=3&id=%s&X-Plex-Token=%s' % (section_id, media_season_id, token)
        if title is not None:
            url = '%s&title.value=%s' % (url, String.Quote(title.encode('utf8')))
        if summary is not None:
            url = '%s&summary.value=%s' % (url, String.Quote(summary.encode('utf8')))

        request = PutRequest(url)
        response = urllib2.urlopen(request)

