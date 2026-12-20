import hashlib
from copy import deepcopy
import unittest
from unittest.mock import MagicMock
from daily_publish import cleanup, disposable, validate_remote


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.store = MagicMock()
        self.run = 'daily-123'
        self.state = {'phase': 'verified_private', 'video_id': 'video', 'verification': {
            'video_id': 'video', 'hd': True, 'processed': True, 'metadata': True, 'private': True}}
        self.entry = {'id': 'file', 'name': 'runs__daily-123__video.mp4', 'parents': ['folder'],
            'mimeType': 'video/mp4', 'appProperties': {'automation_run': self.run,
                'disposable': 'v1', 'workflow_key': hashlib.sha256(b'runs/daily-123/video.mp4').hexdigest()}}
        self.store.folder = 'folder'
        self.store.load.return_value = {'run': self.run, 'video_id': 'video', 'files': [self.entry], 'deleted': []}
        self.store.client.files().get().execute.return_value = self.entry

    def test_failed_and_incomplete_uploads_never_delete(self):
        for phase in ('prepared', 'upload_started', 'uploaded', 'complete'):
            with self.assertRaises(RuntimeError):
                cleanup(self.store, self.run, dict(self.state, phase=phase))
        self.store.client.files().delete.assert_not_called()

    def test_missing_hd_or_metadata_never_deletes(self):
        for flag in ('hd', 'metadata', 'processed', 'private'):
            state = dict(self.state, verification=dict(self.state['verification'], **{flag: False}))
            with self.assertRaises(RuntimeError):
                cleanup(self.store, self.run, state)
        self.store.client.files().delete.assert_not_called()

    def test_unrelated_moved_or_essential_file_rejected(self):
        for edit in ({'parents': ['other']}, {'name': 'runs__daily-123__state.json'},
                     {'appProperties': {'automation_run': 'daily-999'}}):
            self.store.client.files().get().execute.return_value = dict(self.entry, **edit)
            with self.assertRaises(ValueError):
                cleanup(self.store, self.run, self.state)
        self.store.client.files().delete.assert_not_called()

    def test_success_deletes_only_exact_manifest_id_and_is_idempotent(self):
        cleanup(self.store, self.run, self.state)
        self.store.client.files().delete.assert_called_once_with(fileId='file')
        cleanup(self.store, self.run, self.state)
        self.store.client.files().delete.assert_called_once_with(fileId='file')

    def test_already_deleted_id_is_checkpointed(self):
        error = RuntimeError('gone')
        error.resp = type('Response', (), {'status': 404})()
        self.store.client.files().get().execute.side_effect = error
        cleanup(self.store, self.run, self.state)
        self.assertTrue(self.store.load.return_value['complete'])
        self.store.client.files().delete.assert_not_called()

    def test_preserves_essential_data(self):
        for name in ('state.json', 'story.json', 'history.json', 'config.json', 'token.json', 'validation.json'):
            self.assertFalse(disposable(name))
        self.assertTrue(disposable('shot-123.qa.json'))

    def test_metadata_and_hd_gate(self):
        state = {'video_id': 'v', 'story': {'title': 'Title', 'tags': ['money'], 'description': 'Fiction'}}
        video = {'id': 'v', 'snippet': {'channelId': 'c', 'title': 'Title', 'tags': ['money'], 'description': 'Fiction'},
                 'status': {'uploadStatus': 'processed'}, 'processingDetails': {'processingStatus': 'succeeded'},
                 'contentDetails': {'definition': 'sd'}}
        self.assertFalse(validate_remote(video, state, 'c'))
        video['contentDetails']['definition'] = 'hd'
        self.assertTrue(validate_remote(video, state, 'c'))
        with self.assertRaises(RuntimeError):
            validate_remote(video, state, 'wrong-channel')

class RecoveryTests(unittest.TestCase):
    def test_verified_private_run_cannot_be_overwritten_or_uploaded_again(self):
        import long_video
        from unittest.mock import patch
        store = MagicMock()
        store.load.return_value = {'phase': 'verified_private', 'video_id': 'existing'}
        with patch('long_video.w.Store', return_value=store):
            with self.assertRaisesRegex(RuntimeError, 'reconciliation'):
                long_video.save_preparation()
        store.upload.assert_not_called()
        store.save.assert_not_called()

    def test_cleanup_transient_failure_retries_same_file_without_upload(self):
        from unittest.mock import patch
        fixture = CleanupTests()
        fixture.setUp()
        execute = fixture.store.client.files().delete().execute
        fixture.store.client.files().delete.reset_mock()
        execute.side_effect = [RuntimeError('temporary'), {}]
        with patch('daily_publish.time.sleep'):
            cleanup(fixture.store, fixture.run, fixture.state)
        self.assertEqual(execute.call_count, 2)
        for call in fixture.store.client.files().delete.call_args_list:
            self.assertEqual(call.kwargs, {'fileId': 'file'})
        fixture.store.upload.assert_not_called()

    def test_cleanup_manifest_is_saved_before_delete_and_all_pages_are_read(self):
        fixture = CleanupTests()
        fixture.setUp()
        fixture.store.load.return_value = None
        fixture.store.client.files().list().execute.side_effect = [
            {'files': [fixture.entry], 'nextPageToken': 'page2'}, {'files': []}]
        saved = []
        fixture.store.save.side_effect = lambda key, value: saved.append(key)
        def delete():
            self.assertTrue(saved)
            return {}
        fixture.store.client.files().delete().execute.side_effect = delete
        cleanup(fixture.store, fixture.run, fixture.state)
        self.assertEqual(fixture.store.client.files().list().execute.call_count, 2)

    def test_exact_description_required(self):
        state = {'video_id': 'v', 'upload_description': 'Fiction\n\nMusic credit',
                 'story': {'title': 'T', 'description': 'Fiction', 'tags': []}}
        video = {'id': 'v', 'snippet': {'title': 'T', 'description': 'Fiction with unexpected text',
                 'tags': [], 'channelId': 'c'}, 'status': {'uploadStatus': 'processed'}}
        with self.assertRaisesRegex(RuntimeError, 'metadata'):
            validate_remote(video, state, 'c')

    def test_disposable_drive_files_tagged_without_tagging_credentials(self):
        import workflow
        from unittest.mock import patch
        store = workflow.Store.__new__(workflow.Store)
        store.client, store.folder = MagicMock(), 'folder'
        store.find, store.check_private, store.check_quota = MagicMock(return_value=None), MagicMock(), MagicMock()
        with patch.dict('os.environ', {'RUN_SCOPED_CLEANUP': 'true'}):
            body = store.metadata('runs/daily-123/video.mp4', 'id')
            self.assertEqual(body['appProperties']['automation_run'], 'daily-123')
            body = store.metadata('runs/daily-123/state.json', 'id')
            self.assertNotIn('disposable', body['appProperties'])

class PrivateVisibilityTests(unittest.TestCase):
    def run_private_verification(self, privacy, *, repair_tags=False, repair_succeeds=True, cleanup_media=False):
        import daily_publish
        from unittest.mock import patch
        state = {'phase': 'complete', 'video_id': 'v', 'thumbnail_uploaded': True,
            'hash': 'hash', 'story': {'title': 'T', 'description': 'Fiction', 'tags': []}}
        video = {'id': 'v', 'snippet': {'channelId': 'c', 'title': 'T', 'description': 'Fiction', 'tags': []},
            'status': {'privacyStatus': privacy, 'uploadStatus': 'processed'},
            'processingDetails': {'processingStatus': 'succeeded'}, 'contentDetails': {'definition': 'hd'}}
        store, client = MagicMock(), MagicMock()
        store.load.side_effect = [state, []]
        client.videos().list().execute.return_value = {'items': [video]}
        if repair_tags:
            from fluency_lessons import PREFIX
            state.update(format='english-fluency', captions_uploaded=True)
            state['story']['tags'] = [PREFIX, 'English practice']
            video['snippet'].update(tags=['unrelated tag'], categoryId='27',
                                    defaultLanguage='en', defaultAudioLanguage='en')
            video['status'].update(license='youtube', selfDeclaredMadeForKids=False,
                                   embeddable=True, publicStatsViewable=True)
            client.videos().update().execute.return_value = {'snippet': video['snippet']}
            client.videos().update.reset_mock()
            restored = deepcopy(video)
            restored['snippet']['tags'] = list(reversed(state['story']['tags']))
            client.videos().list().execute.side_effect = (
                [{'items': [video]}, {'items': [restored]}] if repair_succeeds
                else [{'items': [video]}] * 4)
        env = {'SAVED_RUN_ID': 'daily-123', 'YOUTUBE_TOKEN_JSON': '{}', 'EXPECTED_CHANNEL_ID': 'c'}
        with patch.dict('os.environ', env), patch('workflow.Store', return_value=store), \
             patch.dict('sys.modules', {
                 'google.oauth2.credentials': MagicMock(),
                 'googleapiclient.discovery': MagicMock(build=MagicMock(return_value=client))}), \
             patch('daily_publish.cleanup') as clean, patch('daily_publish.time.sleep'):
            if repair_tags and privacy == 'private' and not cleanup_media:
                self.assertTrue(daily_publish.main(cleanup_media=False))
                self.assertEqual(state['phase'], 'verified_private')
                self.assertEqual(state['verification']['tags_match'], repair_succeeds)
                expected_snippet = {field: value for field, value in restored['snippet'].items()
                                    if field != 'channelId'}
                expected_snippet['tags'] = state['story']['tags']
                client.videos().update.assert_called_once_with(
                    part='snippet', body={'id': 'v', 'snippet': expected_snippet})
                clean.assert_not_called()
            elif privacy == 'private':
                daily_publish.main()
                self.assertEqual(state['phase'], 'verified_private')
                clean.assert_called_once_with(store, 'daily-123', state)
                if repair_tags:
                    self.assertFalse(state['verification']['tags_match'])
            else:
                with self.assertRaisesRegex(RuntimeError, 'remain private'):
                    daily_publish.main(cleanup_media=not repair_tags)
                clean.assert_not_called()
            if cleanup_media or not repair_tags or privacy != 'private':
                client.videos().update.assert_not_called()
            client.videos().insert.assert_not_called()

    def test_verified_private_upload_never_changes_visibility_or_reuploads(self):
        self.run_private_verification('private')

    def test_public_or_unlisted_video_preserves_media(self):
        for privacy in ('public', 'unlisted'):
            self.run_private_verification(privacy)

    def test_private_english_upload_restores_replaced_tags_and_verifies_readback(self):
        self.run_private_verification('private', repair_tags=True)

    def test_failed_tag_restoration_still_marks_private_upload_verified(self):
        self.run_private_verification('private', repair_tags=True, repair_succeeds=False)

    def test_cleanup_rechecks_and_accepts_persistent_tag_mismatch(self):
        self.run_private_verification('private', repair_tags=True, repair_succeeds=False, cleanup_media=True)

    def test_tag_mismatch_cannot_modify_a_public_video(self):
        self.run_private_verification('public', repair_tags=True)


class PreviousCleanupTests(unittest.TestCase):
    def test_sweep_cleans_only_older_verified_runs_across_pages(self):
        from daily_publish import cleanup_previous_runs
        from unittest.mock import patch

        def tagged(run):
            return {'appProperties': {'automation_run': run}}

        store, client = MagicMock(), MagicMock()
        store.client.files().list().execute.side_effect = [
            {'files': [tagged('daily-100'), tagged('daily-102')], 'nextPageToken': 'next'},
            {'files': [tagged('daily-100'), tagged('daily-101'), tagged('daily-103'), tagged('foreign')]},
        ]
        state = {'video_id': 'verified'}
        with patch('daily_publish.verify_run', side_effect=[state, RuntimeError('no upload')]) as verify, \
             patch('daily_publish.cleanup') as clean:
            cleanup_previous_runs(store, client, 'daily-102', 'channel')

        self.assertEqual([call.args[2] for call in verify.call_args_list], ['daily-100', 'daily-101'])
        self.assertTrue(all(call.kwargs == {'wait': False} for call in verify.call_args_list))
        clean.assert_called_once_with(store, 'daily-100', state)


class PublicPublicationTests(unittest.TestCase):
    def fixtures(self):
        state={'phase':'uploaded','video_id':'v','thumbnail_uploaded':True,'hash':'hash',
               'publication_mode':'public','story':{'title':'Lesson','description':'Practice','tags':[]}}
        video={'id':'v','snippet':{'channelId':'c','title':'Lesson','description':'Practice','tags':[]},
               'status':{'privacyStatus':'private','uploadStatus':'processed','license':'youtube','embeddable':True},
               'processingDetails':{'processingStatus':'succeeded'},'contentDetails':{'definition':'hd'}}
        store,client=MagicMock(),MagicMock()
        store.load.side_effect=[state,[]]
        public=deepcopy(video);public['status']['privacyStatus']='public'
        return store,client,state,video,public

    def test_verified_upload_publishes_and_retry_does_not_publish_twice(self):
        from daily_publish import verify_run
        store,client,state,video,public=self.fixtures()
        client.videos().list().execute.side_effect=[{'items':[video]},{'items':[public]}]
        result=verify_run(store,client,'daily-123','c')
        self.assertEqual(result['phase'],'verified_public')
        self.assertTrue(result['verification']['public'])
        request=client.videos().update.call_args.kwargs
        self.assertEqual(request['part'],'status')
        self.assertEqual(request['body']['status']['privacyStatus'],'public')
        self.assertEqual(request['body']['status']['license'],'youtube')
        client.videos().update.reset_mock()
        client.videos().list().execute.side_effect=None
        client.videos().list().execute.return_value={'items':[public]}
        store.load.side_effect=[result,[]]
        verify_run(store,client,'daily-123','c')
        client.videos().update.assert_not_called()

    def test_failed_public_readback_keeps_media_and_does_not_claim_success(self):
        from daily_publish import verify_run
        store,client,state,video,public=self.fixtures()
        client.videos().list().execute.return_value={'items':[video]}
        from unittest.mock import patch
        with patch('daily_publish.time.sleep'), self.assertRaisesRegex(RuntimeError,'readback incomplete'):
            verify_run(store,client,'daily-123','c')
        self.assertNotEqual(state['phase'],'verified_public')
        store.client.files().delete.assert_not_called()

    def test_public_cleanup_requires_verified_public_receipt(self):
        fixture=CleanupTests();fixture.setUp()
        state=deepcopy(fixture.state);state['publication_mode']='public'
        with self.assertRaises(RuntimeError):cleanup(fixture.store,fixture.run,state)
        state['phase']='verified_public';state['verification']['public']=True
        cleanup(fixture.store,fixture.run,state)
        fixture.store.client.files().delete.assert_called_once_with(fileId='file')

class PublicationReadbackRecoveryTests(PublicPublicationTests):
    def test_stale_private_readback_is_polled_without_repeating_status_update(self):
        from daily_publish import verify_run
        from unittest.mock import patch
        store,client,state,video,public=self.fixtures()
        client.videos().list().execute.side_effect=[{'items':[video]},{'items':[video]},{'items':[]},{'items':[public]}]
        with patch('daily_publish.time.sleep') as sleep:
            result=verify_run(store,client,'daily-123','c')
        self.assertEqual(result['phase'],'verified_public')
        self.assertEqual(sleep.call_count,2)
        client.videos().update.assert_called_once()
        client.videos().insert.assert_not_called()

class DescriptionReadbackTests(unittest.TestCase):
    def fixture(self,remote):
        state={'phase':'complete','video_id':'v','upload_description':'Useful description\r\n\r\nChapters\r\n00:00 Start\r\n00:45 Keep going\r\n\r\n',
               'story':{'title':'Title','description':'Fallback','tags':['motivation']}}
        video={'id':'v','snippet':{'channelId':'c','title':'Title','description':remote,'tags':['motivation']},
               'status':{'privacyStatus':'private','uploadStatus':'processed'},
               'processingDetails':{'processingStatus':'succeeded'},'contentDetails':{'definition':'hd'}}
        return video,state

    def test_youtube_terminal_newline_and_crlf_normalization_is_accepted(self):
        video,state=self.fixture('Useful description\n\nChapters\n00:00 Start\n00:45 Keep going')
        self.assertTrue(validate_remote(video,state,'c'))

    def test_real_content_chapter_and_paragraph_changes_remain_errors(self):
        correct='Useful description\n\nChapters\n00:00 Start\n00:45 Keep going'
        for changed in (correct.replace('Keep going','Give up'),correct.replace('00:45','01:45'),
                        correct.replace('\n\nChapters','\nChapters'),' '+correct,correct+'\nAn extra claim',None):
            with self.subTest(changed=changed):
                video,state=self.fixture(changed)
                with self.assertRaisesRegex(RuntimeError,'description'):validate_remote(video,state,'c')

class SyntheticDisclosureTests(unittest.TestCase):
    def test_missing_list_field_is_verified_by_write_ack_not_ignored(self):
        from daily_publish import ensure_synthetic_disclosure,disclosure_confirmed
        store,client=MagicMock(),MagicMock()
        state={'format':'motivational-v1','video_id':'v'}
        video={'id':'v','snippet':{'channelId':'c'},'status':{'privacyStatus':'private','license':'youtube',
               'embeddable':True,'publicStatsViewable':True,'selfDeclaredMadeForKids':False}}
        client.videos().update().execute.return_value={'id':'v','status':{'containsSyntheticMedia':True}}
        ensure_synthetic_disclosure(store,client,'key',state,video,'c')
        self.assertTrue(disclosure_confirmed(state))
        sent=client.videos().update.call_args.kwargs['body']['status']
        self.assertTrue(sent['containsSyntheticMedia']);self.assertTrue(sent['embeddable'])
        self.assertEqual(sent['privacyStatus'],'private');self.assertFalse(sent['selfDeclaredMadeForKids'])
        client.videos().update.reset_mock()
        ensure_synthetic_disclosure(store,client,'key',state,video,'c')
        client.videos().update.assert_not_called()

    def test_missing_or_wrong_write_ack_is_bounded_and_fails_closed(self):
        from daily_publish import ensure_synthetic_disclosure,disclosure_confirmed
        from unittest.mock import patch
        for response in ({'id':'v','status':{}},{'id':'wrong','status':{'containsSyntheticMedia':True}}):
            store,client=MagicMock(),MagicMock();state={'format':'motivational-v1','video_id':'v'}
            video={'id':'v','snippet':{'channelId':'c'},'status':{'privacyStatus':'private'}}
            client.videos().update().execute.return_value=response
            client.videos().update.reset_mock()
            with patch('daily_publish.time.sleep'),self.assertRaisesRegex(RuntimeError,'three attempts'):
                ensure_synthetic_disclosure(store,client,'key',state,video,'c')
            self.assertEqual(client.videos().update.call_count,3)
            self.assertFalse(disclosure_confirmed(state));store.save.assert_not_called()

    def test_foreign_video_cannot_be_updated(self):
        from daily_publish import ensure_synthetic_disclosure
        store,client=MagicMock(),MagicMock();state={'format':'motivational-v1','video_id':'v'}
        with self.assertRaisesRegex(RuntimeError,'identity'):
            ensure_synthetic_disclosure(store,client,'key',state,{'id':'other'},'c')
        client.videos().update.assert_not_called()

    def test_full_motivational_publish_handles_list_omission_and_keeps_disclosure(self):
        from daily_publish import verify_run
        store,client,state,video,public=PublicPublicationTests().fixtures()
        state.update(format='motivational-v1',captions_uploaded=True,caption_id='cc')
        state['story']['tags']=['motivation']
        for resource in (video,public):
            resource['snippet'].update(categoryId='27',defaultLanguage='en',defaultAudioLanguage='en',tags=['motivation'])
            resource['status'].update(selfDeclaredMadeForKids=False,publicStatsViewable=True)
        client.captions().list().execute.return_value={'items':[{'id':'cc','snippet':{'language':'en','status':'serving','isDraft':False}}]}
        client.videos().list().execute.side_effect=[{'items':[video]},{'items':[public]}]
        client.videos().update().execute.return_value={'id':'v','status':{'containsSyntheticMedia':True}}
        client.videos().update.reset_mock()
        result=verify_run(store,client,'daily-123','c')
        self.assertEqual(result['phase'],'verified_public')
        self.assertEqual(client.videos().update.call_count,2)
        for call in client.videos().update.call_args_list:
            self.assertTrue(call.kwargs['body']['status']['containsSyntheticMedia'])
        self.assertEqual(result['synthetic_disclosure']['video_id'],'v')
