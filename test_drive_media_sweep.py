import datetime as dt,hashlib,unittest
from unittest.mock import Mock
from drive_media_sweep import eligible,Sweep
class SweepSafetyTests(unittest.TestCase):
 def setUp(self):
  self.now=dt.datetime(2026,12,17,8,tzinfo=dt.timezone.utc)
  key='runs/daily-12345678901/video.mp4'
  self.item=dict(id='video',name=key.replace('/','__'),parents=['folder'],size='100',mimeType='video/mp4',modifiedTime='2026-12-10T00:00:00Z',appProperties={'workflow_key':hashlib.sha256(key.encode()).hexdigest()})
 def test_old_tagged_video_is_identified(self):
  value=eligible(self.item,'folder',self.now);self.assertEqual(value['run_id'],'12345678901');self.assertEqual(value['size'],100)
 def test_wrong_folder_untagged_changed_name_and_records_are_retained(self):
  for change in [dict(parents=['other']),dict(appProperties={}),dict(name='personal.mp4'),dict(name='runs__daily-12345678901__state.json'),dict(trashed=True),dict(mimeType='application/vnd.google-apps.folder')]:
   with self.subTest(change=change):self.assertIsNone(eligible(dict(self.item,**change),'folder',self.now))
 def test_recent_work_is_retained(self):
  self.item['modifiedTime']='2026-12-17T07:59:00Z';self.assertIsNone(eligible(self.item,'folder',self.now))
 def test_explicit_owner_sweep_can_include_recent_completed_run_media(self):
  self.item['modifiedTime']='2026-12-17T07:59:00Z'
  self.assertEqual(eligible(self.item,'folder',self.now,include_recent=True)['run_id'],'12345678901')
 def test_running_or_unknown_github_run_is_not_deleted(self):
  for status,code in [('in_progress',200),('queued',200),('waiting',200),('pending',200),(None,404)]:
   s=Sweep.__new__(Sweep);s.statuses={};s.repo='owner/repo';s.session=Mock();response=s.session.get.return_value;response.status_code=code;response.json.return_value={'status':status}
   self.assertFalse(s.completed('12345678901'))
 def test_completed_github_run_is_eligible_and_cached(self):
  s=Sweep.__new__(Sweep);s.statuses={};s.repo='owner/repo';s.session=Mock();response=s.session.get.return_value;response.status_code=200;response.json.return_value={'status':'completed'}
  self.assertTrue(s.completed('12345678901'));self.assertTrue(s.completed('12345678901'));s.session.get.assert_called_once()
 def test_api_permission_failure_does_not_allow_deletion(self):
  s=Sweep.__new__(Sweep);s.statuses={};s.repo='owner/repo';s.session=Mock();response=s.session.get.return_value;response.status_code=403;response.raise_for_status.side_effect=RuntimeError('permission denied')
  with self.assertRaises(RuntimeError):s.completed('12345678901')
