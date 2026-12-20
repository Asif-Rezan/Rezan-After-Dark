import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch,MagicMock
import motivation_pipeline as m
from fluency_upload import video_body


def plan():
    return dict(format=m.FORMAT,title='Start Again: Build Real Discipline Today',description='A practical motivational episode.',
        tags=['motivation','discipline','start again'],thumbnail_text='START AGAIN TODAY',thumbnail_prompt='A determined adult in a real workshop.',
        chapters=[dict(title=f'Step {i}',narration=' '.join(['progress']*100),
        images=[f'A realistic photograph of a different real action chapter {i} scene {j} outdoors natural sunlight' for j in range(9)]) for i in range(12)])


class MotivationTests(unittest.TestCase):
    def test_plan_requires_distinct_108_visuals_and_bounded_narration(self):
        self.assertEqual(m.validate_plan(plan())['format'],m.FORMAT)
        for mutation in ('short','duplicate','missing'):
            p=plan()
            if mutation=='short':p['chapters'][0]['narration']='Too short.'
            elif mutation=='duplicate':p['chapters'][0]['images'][1]=p['chapters'][0]['images'][0]
            else:p['chapters'].pop()
            with self.assertRaises(ValueError):m.validate_plan(p)

    def test_repeated_topics_fail_before_script_or_media(self):
        p=plan();p.pop('chapters');p['chapter_titles']=['Step']*12
        with patch.object(m,'ask',return_value=p) as ask:
            with self.assertRaisesRegex(ValueError,'Repeated'):m.create_plan([{'title':p['title']}])
        self.assertEqual(ask.call_count,3)

    def test_ambiguous_upload_cannot_insert_twice(self):
        store=MagicMock();store.load.return_value={'phase':'upload_started','format':m.FORMAT}
        with tempfile.TemporaryDirectory() as tmp,patch.object(m,'context',return_value=(store,'daily-123')),patch('workflow.upload_private') as insert:
            with self.assertRaisesRegex(RuntimeError,'Ambiguous'):m.execute('upload',Path(tmp))
            insert.assert_not_called()

    def test_youtube_disclosure_and_english_details(self):
        body=video_body(plan(),'Description','27')
        self.assertTrue(body['status']['containsSyntheticMedia'])
        self.assertFalse(body['status']['selfDeclaredMadeForKids'])
        self.assertEqual(body['snippet']['defaultAudioLanguage'],'en')
        self.assertEqual(body['status']['privacyStatus'],'private')

    @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg required')
    def test_real_render_five_second_camera_motion_and_voice_pacing(self):
        from PIL import Image,ImageDraw
        from workflow import probe
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);im=Image.new('RGB',(640,360),'#477138');ImageDraw.Draw(im).rectangle((50,70,220,300),fill='#efb46f');im.save(root/'frame.png')
            m.command(['ffmpeg','-y','-v','error','-i',root/'frame.png','-vf',m.shot_filter(2),'-frames:v','150','-c:v','libx264','-preset','ultrafast','-threads','2',root/'clip.mp4'])
            info=probe(root/'clip.mp4')
            self.assertAlmostEqual(float(info['format']['duration']),5,places=2)
            self.assertEqual(info['streams'][0]['nb_frames'],'150')
            self.assertEqual(info['streams'][0]['width'],1280)
            m.command(['ffmpeg','-y','-v','error','-f','lavfi','-i','sine=frequency=440:duration=4','-ar','24000',root/'raw.wav'])
            m.fit_voice(root/'raw.wav',root/'fit.wav',5)
            self.assertAlmostEqual(m.duration(root/'fit.wav'),5,places=2)
            with self.assertRaisesRegex(ValueError,'natural'):m.fit_voice(root/'raw.wav',root/'bad.wav',45)
