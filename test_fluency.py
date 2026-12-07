import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave
from PIL import Image, ImageChops
from fluency_lessons import validate_lesson, generate_lesson
from fluency_render import CharacterAnimator, background, lesson_frame, thumbnail
from fluency_video import prepare_audio, digest, daily

EXAMPLE = Path(__file__).parent/'examples'/'ordering-coffee.json'

def package():
    return dict(angle='Ordering Coffee Politely',headline=['ORDER COFFEE','WITH CONFIDENCE'],
        title='Order Coffee Politely | Essential A2 English Conversation',
        description='Build confidence ordering coffee with A2 English conversation practice. These three original dialogues include English speaking practice, shadowing, listen and repeat activities, subtitles and pauses for your own answers.',
        tags=['order coffee in English','A2 English conversation','English speaking practice','English conversation practice','English listening practice','English shadowing','listen and repeat','cafe English phrases'])

class FluencyTests(unittest.TestCase):
    def setUp(self):
        self.lesson = json.loads(EXAMPLE.read_text())

    def test_unknown_speaker_and_invalid_roleplay_rejected(self):
        bad = copy.deepcopy(self.lesson); bad['turns'][0]['speaker'] = 'Narrator'
        with self.assertRaises(ValueError): validate_lesson(bad)
        bad = copy.deepcopy(self.lesson); bad['turns'][14]['pause'] = .2
        with self.assertRaises(ValueError): validate_lesson(bad)

    def test_both_speakers_required(self):
        for turn in self.lesson['turns']: turn['speaker'] = 'Emma'
        with self.assertRaises(ValueError): validate_lesson(self.lesson)

    def test_generated_lessons_rotate_topic_and_include_learning_practice(self):
        def ask(prompt, schema):
            if 'headline' in schema['properties']:
                return package()
            situation = prompt.split('Situation ')[1].split(' ')[0]
            return {'dialogue':{f'line_{i+1:02}':
                f'Could you please tell me what you would like for order {situation}?' if i%2==0 else
                'I would like a small coffee with oat milk please.' for i in range(16)}}
        lesson=generate_lesson('2026-11-10',[],ask)
        next_lesson=generate_lesson('2026-11-10',[{'topic_id':lesson['topic_id']}],ask)
        self.assertNotEqual(lesson['topic_id'],next_lesson['topic_id'])
        self.assertEqual({t['section'] for t in lesson['turns']},{'LISTEN','REPEAT','YOUR TURN','FINISH'})

    def test_new_packaging_cannot_reuse_a_previous_conversation(self):
        from fluency_lessons import dialogue_hash

        line = 'Could you please tell me what you would like today?'
        fingerprint = dialogue_hash([{'text': line}] * 16)
        history = [{'dialogue_hashes': [fingerprint]}]

        def ask(prompt, schema):
            if 'headline' in schema['properties']:
                return package()
            return {'dialogue': {f'line_{i:02}': line.upper() for i in range(1, 17)}}

        with self.assertRaisesRegex(ValueError, 'Generated dialogue failed validation'):
            generate_lesson('2026-11-10', history, ask)

    def test_audio_cache_is_speaker_sensitive_and_repeat_is_reused(self):
        lesson=copy.deepcopy(self.lesson)
        lesson['turns']=[dict(speaker=s,text='Hello there.',section='LISTEN',pause=.5) for s in ['Alex','Emma','Alex']]
        calls=[]
        def fake(text,speaker,path,backend):
            calls.append(speaker)
            with wave.open(str(path),'wb') as audio:
                audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(24000)
                audio.writeframes(b'\1\0'*24000)
        with tempfile.TemporaryDirectory() as temp, patch('fluency_video.make_speech',side_effect=fake):
            root=Path(temp)
            events,total=prepare_audio(lesson,root,'kokoro')
            self.assertEqual(calls,['Alex','Emma'])
            self.assertAlmostEqual(total,4.5)
            self.assertAlmostEqual(events[2]['start'],1.5)
            with wave.open(str(root/'narration.wav')) as audio:
                self.assertEqual(audio.getnframes(),108000)

    def test_speech_errors_do_not_promote_pending_cache(self):
        with tempfile.TemporaryDirectory() as temp, patch('fluency_video.make_speech',side_effect=RuntimeError('failed')):
            with self.assertRaises(RuntimeError): prepare_audio(self.lesson,Path(temp),'kokoro')
            self.assertFalse(any((Path(temp)/'speech').glob('[!-]*.wav')))

    def test_character_animation_changes_pixels_without_moving_subtitles(self):
        anim=CharacterAnimator()
        a=anim.frame(0,'Alex',.8); b=anim.frame(.7,'Alex',.8)
        self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
        turn=self.lesson['turns'][3]
        a=lesson_frame(a,self.lesson,turn,.5)
        b=lesson_frame(b,self.lesson,turn,.5)
        self.assertIsNone(ImageChops.difference(a.crop((400,190,880,409)),b.crop((400,190,880,409))).getbbox())


    def test_mouth_changes_only_for_the_current_speaker(self):
        anim=CharacterAnimator()
        rest=anim.frame(0,None,0)
        talking=anim.frame(0,'Alex',1)
        self.assertIsNotNone(ImageChops.difference(rest.crop((220,263,330,332)),talking.crop((220,263,330,332))).getbbox())
        self.assertIsNone(ImageChops.difference(rest.crop((640,120,1280,720)),talking.crop((640,120,1280,720))).getbbox())


    def test_arms_stay_inside_safe_frame_and_clear_of_subtitle_mask(self):
        animator=CharacterAnimator()
        white=Image.new('RGB',(1280,720),'white')
        for speaker in ('Alex','Emma'):
            for index in range(36):
                frame=animator.frame(index/6,speaker,1.)
                foreground=ImageChops.difference(frame,white).convert('L').point(lambda value:255 if value>40 else 0)
                bounds=foreground.getbbox()
                self.assertGreaterEqual(bounds[0],90)
                self.assertLessEqual(bounds[2],1190)
                self.assertIsNone(foreground.crop((366,180,914,410)).getbbox(),
                                  f'Character covered by subtitle mask: {speaker}, frame {index}')

    def test_every_sample_caption_fits_safe_region(self):
        bg=background()
        for turn in self.lesson['turns']:
            self.assertEqual(lesson_frame(bg,self.lesson,turn,.5).size,(1280,720))

    def test_white_thumbnail_has_two_characters_with_different_expressions(self):
        from PIL import ImageChops
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'thumbnail.png'
            thumbnail(dict(self.lesson, thumbnail_variant=0), path)
            first = Image.open(path).copy()
            thumbnail(dict(self.lesson, thumbnail_variant=1), path)
            second = Image.open(path).copy()
            self.assertEqual(first.size, (1280, 720))
            self.assertEqual(first.getpixel((0, 0)), (255, 255, 255))
            for box in [(0, 0, 430, 720), (850, 0, 1280, 720)]:
                self.assertIsNotNone(ImageChops.difference(first.crop(box), second.crop(box)).getbbox())
            self.assertIsNone(ImageChops.difference(
                first.crop((430, 0, 850, 720)), second.crop((430, 0, 850, 720))).getbbox())

    def test_ambiguous_upload_never_regenerates_or_reinserts(self):
        class Store:
            def load(self,key,default): return {'phase':'upload_started'}
        with patch('workflow.Store',Store), patch.dict('os.environ',{'SAVED_RUN_ID':'daily-123','DAILY_ENABLED':'true'}), patch('fluency_video.render') as render:
            with self.assertRaisesRegex(RuntimeError,'ambiguous'): daily(Path('unused'))
            render.assert_not_called()

    def test_upload_only_recovery_never_generates_a_missing_lesson(self):
        class Store:
            def load(self,key,default): return default
        with patch('workflow.Store',Store), patch.dict('os.environ',{'SAVED_RUN_ID':'daily-123','DAILY_ENABLED':'true'}), patch('fluency_video.generate_lesson') as generate:
            with tempfile.TemporaryDirectory() as temp:
                with self.assertRaisesRegex(RuntimeError,'No saved'): daily(Path(temp),True)
            generate.assert_not_called()


class FluencyUploadTests(unittest.TestCase):
    def setUp(self):
        self.lesson=json.loads(EXAMPLE.read_text())

    def test_topic_metadata_does_not_require_sleep_series_prefix(self):
        lesson=copy.deepcopy(self.lesson)
        lesson.update(title='Ordering Coffee | Essential A2 English Conversation',
                      description='Practice ordering coffee with listening and speaking exercises.',
                      tags=['English conversation practice','ordering coffee in English'])
        validate_lesson(lesson)

    def test_youtube_reordered_tags_do_not_reject_an_otherwise_valid_upload(self):
        from daily_publish import validate_remote
        state={'video_id':'v','story':self.lesson,'format':'english-fluency','captions_uploaded':True}
        video={'id':'v','snippet':{'channelId':'c','title':self.lesson['title'],'description':self.lesson['description'],
            'tags':list(reversed(self.lesson['tags'])),'categoryId':'27','defaultLanguage':'en','defaultAudioLanguage':'en'},
            'status':{'uploadStatus':'processed','privacyStatus':'private','license':'youtube','selfDeclaredMadeForKids':False,
                'embeddable':True,'publicStatsViewable':True},'processingDetails':{'processingStatus':'succeeded'},
            'contentDetails':{'definition':'hd'}}
        self.assertTrue(validate_remote(video,state,'c'))
        video['snippet']['tags']=video['snippet']['tags'][:-1]
        self.assertTrue(validate_remote(video,state,'c'))
        video['snippet']['tags']=list(reversed(self.lesson['tags']))
        state['story']=copy.deepcopy(self.lesson);state['story']['tags']=list(reversed(self.lesson['tags']))
        self.assertTrue(validate_remote(video,state,'c'))

    def test_upload_description_uses_final_audio_chapters_and_relevant_hashtags(self):
        from fluency_upload import lesson_description
        lesson=copy.deepcopy(self.lesson)
        def fake(text,speaker,path,backend):
            with wave.open(str(path),'wb') as audio:
                audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(24000)
                audio.writeframes(b'\1\0'*48000)
        with tempfile.TemporaryDirectory() as temp,patch('fluency_video.make_speech',side_effect=fake):
            root=Path(temp)
            events,total=prepare_audio(lesson,root,'kokoro')
            result=lesson_description(lesson,root/'captions.srt')
            self.assertIn('00:00 Conversation 1 - Listen',result)
            self.assertIn('Listen and repeat',result)
            self.assertIn('#EnglishConversation',result)
            self.assertIn('#A2English',result)
            self.assertLess(len(result),5000)
            broken=root/'broken.srt';broken.write_text('invalid')
            with self.assertRaises(ValueError):lesson_description(lesson,broken)

    def test_upload_fields_are_explicit_and_english_education(self):
        from fluency_upload import video_body
        body=video_body(self.lesson,self.lesson['description'],'27')
        self.assertEqual(body['snippet']['defaultLanguage'],'en')
        self.assertEqual(body['snippet']['defaultAudioLanguage'],'en')
        self.assertEqual(body['snippet']['categoryId'],'27')
        self.assertEqual(body['status'],{'privacyStatus':'private','selfDeclaredMadeForKids':False,
            'license':'youtube','embeddable':True,'publicStatsViewable':True})

    def test_metadata_verification_rejects_missing_caption_or_wrong_language(self):
        from daily_publish import validate_remote
        state={'video_id':'v','story':self.lesson,'format':'english-fluency','captions_uploaded':True}
        video={'id':'v','snippet':{'channelId':'c','title':self.lesson['title'],'description':self.lesson['description'],
            'tags':self.lesson['tags'],'categoryId':'27','defaultLanguage':'en','defaultAudioLanguage':'en'},
            'status':{'uploadStatus':'processed','privacyStatus':'private','license':'youtube','selfDeclaredMadeForKids':False,
                'embeddable':True,'publicStatsViewable':True},'processingDetails':{'processingStatus':'succeeded'},
            'contentDetails':{'definition':'hd'}}
        self.assertTrue(validate_remote(video,state,'c'))
        state['captions_uploaded']=False
        with self.assertRaises(RuntimeError): validate_remote(video,state,'c')
        state['captions_uploaded']=True;video['snippet']['defaultAudioLanguage']='bn'
        with self.assertRaises(RuntimeError): validate_remote(video,state,'c')

    def test_caption_ambiguous_outcome_never_inserts_again(self):
        from unittest.mock import MagicMock
        from fluency_upload import ensure_captions
        client=MagicMock();client.captions().list().execute.return_value={'items':[]}
        client.captions().list.reset_mock()
        store=MagicMock();state={'video_id':'v','thumbnail_uploaded':True,'captions_upload_started':True}
        with tempfile.TemporaryDirectory() as temp, patch('googleapiclient.discovery.build',return_value=client), \
                patch('google.oauth2.credentials.Credentials.from_authorized_user_info'), \
                patch.dict('os.environ',{'YOUTUBE_TOKEN_JSON':'{}'}):
            with self.assertRaisesRegex(RuntimeError,'ambiguous'): ensure_captions(store,'key',state,Path(temp))
        client.captions().insert.assert_not_called()

    def test_existing_caption_track_is_reconciled_without_duplicate_insert(self):
        from unittest.mock import MagicMock
        from fluency_upload import ensure_captions
        client=MagicMock();client.captions().list().execute.return_value={'items':[{
            'id':'caption-1','snippet':{'language':'en','name':'English conversation','status':'serving'}}]}
        client.captions().list.reset_mock()
        store=MagicMock();state={'video_id':'v','thumbnail_uploaded':True,'captions_upload_started':True}
        with tempfile.TemporaryDirectory() as temp, patch('googleapiclient.discovery.build',return_value=client), \
                patch('google.oauth2.credentials.Credentials.from_authorized_user_info'), \
                patch.dict('os.environ',{'YOUTUBE_TOKEN_JSON':'{}'}):
            ensure_captions(store,'key',state,Path(temp))
        self.assertTrue(state['captions_uploaded']);client.captions().insert.assert_not_called()
        for call in client.captions().list.call_args_list:
            self.assertEqual(call.kwargs.get('videoId'),'v')

    def test_each_lesson_renders_a_topic_specific_thumbnail(self):
        from PIL import ImageChops
        other=copy.deepcopy(self.lesson);other['headline']=['PHONE','CALLS','IN ENGLISH']
        with tempfile.TemporaryDirectory() as temp:
            p,q=Path(temp)/'a.png',Path(temp)/'b.png'
            thumbnail(self.lesson,p);thumbnail(other,q)
            self.assertIsNotNone(ImageChops.difference(Image.open(p),Image.open(q)).getbbox())

    def test_external_daily_invocation_is_disabled_by_default(self):
        with patch.dict('os.environ', {'DAILY_ENABLED':'false'}):
            with self.assertRaisesRegex(RuntimeError, 'disabled'): daily(Path('unused'))

    def test_repeated_packaging_stops_after_bounded_attempts(self):
        from fluency_lessons import PREFIX, TOPICS
        calls=[]
        def ask(prompt,schema):
            calls.append(prompt)
            return package()
        history=[{'topic_id':topic[0], 'title':PREFIX+' | Ordering Coffee Politely | A2 Practice',
                  'headline':package()['headline']} for topic in TOPICS]
        with self.assertRaisesRegex(ValueError,'Duplicate title'):
            generate_lesson('2026-11-10',history,ask)
        self.assertEqual(len(calls),3)

if __name__=='__main__': unittest.main()

class BenefitPackagingTests(unittest.TestCase):
    def test_search_terms_power_word_and_truthful_copy_are_required(self):
        from fluency_lessons import validate_package
        validate_package(package())
        for field,value in [('title','A2 English conversation about coffee'),('description','A useful lesson.'),('headline',['HIDDEN SECRET','WATCH THIS NOW']),('title','Order Coffee | Essential English While You Sleep A2')]:
            bad=package();bad[field]=value
            with self.assertRaises(ValueError):validate_package(bad)
    def test_oversized_copy_is_rewritten_instead_of_shrunk_or_cut(self):
        from fluency_lessons import validate_package
        bad=package();bad['headline']=['ORDER COFFEE POLITELY','WITH CONFIDENCE TODAY']
        with self.assertRaises(ValueError):validate_package(bad)
    def test_new_layout_has_mobile_sized_type_and_no_character_overlap(self):
        package_data=package();package_data.update(level='A2',packaging_version=2,thumbnail_variant=2)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'thumbnail.png';thumbnail(package_data,path)
            receipt=json.loads(path.with_suffix('.design.json').read_text())
            self.assertGreaterEqual(min(receipt['font_sizes']),100)
            self.assertLess(receipt['text_region'][2],receipt['character_region'][0])
            self.assertEqual(receipt['headline'],package_data['headline'])
    def test_invalid_package_retries_before_generating_dialogue(self):
        calls=[]
        def ask(prompt,schema):
            calls.append(prompt)
            if len(calls)==1:
                bad=package();bad['headline']=['TOO MANY WORDS HERE','ANOTHER VERY LONG LINE'];return bad
            if 'benefit' in schema['properties']:return {'action':'ORDER COFFEE','benefit':'WITH CONFIDENCE'}
            if 'headline' in schema['properties']:return package()
            situation=prompt.split('Situation ')[1].split(' ')[0]
            return {'dialogue':{f'line_{i+1:02}':f'Could you please tell me what you would like for order {situation}?' if i%2==0 else 'I would like a small coffee with oat milk please.' for i in range(16)}}
        result=generate_lesson('2026-11-10',[],ask)
        self.assertEqual(result['packaging_version'],2)
        self.assertEqual(len(calls),5)
        self.assertIn('thumbnail learning benefit',calls[1])
