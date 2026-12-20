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

class GenerationRecoveryTests(unittest.TestCase):
    @staticmethod
    def sentence(marker='word'):
        return ' '.join([marker]*15)

    def test_replays_observed_short_model_output_then_adds_new_example(self):
        # Real failure returned 12,12,11,11,9,9,11-word sentences (75 total).
        initial=' '.join(' '.join([f'initial{i}']*(n-1))+f' end{i}.' for i,n in enumerate([12,12,11,11,9,9,11]))
        continuation=' '.join(' '.join([f'example{i}']*14)+f' done{i}.' for i in range(2))
        with patch.object(m,'ask',side_effect=[{'narration':initial},{'narration':continuation}]) as ask:
            text=m.narration_chapter('Build discipline','Start small',0,[])
        self.assertEqual(len(text.split()),105)
        self.assertTrue(text.startswith(initial))
        self.assertIn('ONLY NEW material',ask.call_args_list[1].args[0])
        self.assertIn('75 words',ask.call_args_list[1].args[0])

    def test_repeated_short_output_cannot_pad_or_loop_forever(self):
        sentence='One small useful step can begin a steady change in your daily routine.'
        with patch.object(m,'ask',return_value={'narration':sentence}) as ask:
            with self.assertRaisesRegex(ValueError,'six attempts'):m.narration_chapter('Topic','Chapter',0,[])
        self.assertEqual(ask.call_count,6)
        self.assertIn('different specific example',ask.call_args_list[2].args[0])

    def test_does_not_cut_an_overlong_sentence_to_fill_budget(self):
        self.assertEqual(m.spoken_sentences('A complete sentence here. Unfinished text'),['A complete sentence here.'])

    def test_visual_repair_reports_duplicate_prompts(self):
        good=[f'A real adult working carefully outdoors in scene number {i}' for i in range(9)]
        with patch.object(m,'ask',side_effect=[{'images':['short']*9},{'images':good}]) as ask:
            self.assertEqual(m.chapter_images('Topic','Chapter','Narration'),good)
        self.assertIn('Previous prompts failed',ask.call_args_list[1].args[0])

    def test_saved_narration_is_not_recreated_after_image_failure(self):
        p=plan();p['chapter_titles']=[c['title'] for c in p['chapters']]
        del p['chapters'][-1]['images']
        with patch.object(m,'narration_chapter') as voice,patch.object(m,'chapter_images',return_value=plan()['chapters'][-1]['images']) as images:
            result=m.create_plan([],draft=p)
        voice.assert_not_called();images.assert_called_once()
        self.assertEqual(len(result['chapters']),12)

    def test_completed_chapters_checkpointed_before_later_failure(self):
        p=plan();p['chapter_titles']=[c['title'] for c in p['chapters']];p['chapters']=p['chapters'][:10]
        snapshots=[]
        def save(value):snapshots.append(copy.deepcopy(value))
        with patch.object(m,'narration_chapter',return_value=self.sentence()*7),patch.object(m,'chapter_images',side_effect=RuntimeError('temporary visual failure')):
            with self.assertRaisesRegex(RuntimeError,'temporary'):m.create_plan([],draft=p,save=save)
        self.assertEqual(len(snapshots[-1]['chapters']),11)
        self.assertIn('narration',snapshots[-1]['chapters'][-1])
        self.assertNotIn('images',snapshots[-1]['chapters'][-1])

    def test_repair_prompts_get_distinct_reproducible_seeds(self):
        response={'choices':[{'message':{'content':'{"narration":"Ready."}'}}]}
        with patch('story_cpu.request_story',return_value=response) as request:
            for prompt in ('original','repair with example','original'):
                m.ask(prompt,{'narration':{'type':'string'}})
        seeds=[c.args[1]['seed'] for c in request.call_args_list]
        self.assertNotEqual(seeds[0],seeds[1]);self.assertEqual(seeds[0],seeds[2])
