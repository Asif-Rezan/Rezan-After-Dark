import unittest
from fluency_lessons import repair_title
class TitleRepairTests(unittest.TestCase):
 def test_ai_situation_gets_all_required_search_labels(self):
  data=dict(angle='Ordering coffee',title='Coffee please',headline=['ORDER COFFEE','WITH CONFIDENCE'])
  result=repair_title(data,lambda prompt,schema:dict(power='Practical',situation='Ordering Coffee Politely'))
  self.assertEqual(result['title'],'Practical Ordering Coffee Politely | A2 English Conversation Practice')
  self.assertEqual(result['headline'],data['headline']);self.assertLessEqual(len(result['title']),95)
 def test_invalid_model_fields_not_silently_accepted(self):
  with self.assertRaises(Exception):repair_title(dict(angle='Coffee'),lambda *args:dict(power='Miracle',situation='Coffee'))

class HeadlineRepairTests(unittest.TestCase):
 def test_complete_words_reflow_without_ai(self):
  from fluency_lessons import repair_headline
  p=dict(angle='Ordering coffee',headline=['ORDER','COFFEE WITH CONFIDENCE'])
  result=repair_headline(p,lambda *args:self.fail('No model call required'))
  self.assertEqual(' '.join(result['headline']),'ORDER COFFEE WITH CONFIDENCE')
 def test_invalid_count_repaired_in_small_request(self):
  from fluency_lessons import repair_headline
  p=dict(angle='Ordering coffee',headline=['COFFEE','PLEASE'])
  result=repair_headline(p,lambda *args:dict(action='ORDER COFFEE',benefit='WITH CONFIDENCE'))
  self.assertEqual(' '.join(result['headline']),'ORDER COFFEE WITH CONFIDENCE')

 def test_long_repair_retries_only_headline_with_feedback(self):
  from fluency_lessons import repair_headline
  p=dict(angle='Ordering coffee',title='Keep original title',headline=['COFFEE','PLEASE'])
  calls=[]
  def ask(prompt,schema):
   calls.append(prompt)
   return dict(action='UNNECESSARILYWIDEWORDTHATCANNOTFIT AT ALL',benefit='WITH CONFIDENCE') if len(calls)==1 else dict(action='ORDER COFFEE',benefit='WITH CONFIDENCE')
  result=repair_headline(p,ask)
  self.assertEqual(result['title'],p['title']);self.assertEqual(len(calls),2)
  self.assertIn('UNNECESSARILYWIDEWORDTHATCANNOTFIT',calls[1])
 def test_bad_repair_is_bounded(self):
  from fluency_lessons import repair_headline
  calls=[]
  def ask(*args):calls.append(1);return dict(action='TOO MANY WORDS HERE',benefit='MORE WORDS HERE AGAIN')
  with self.assertRaisesRegex(ValueError,'three measured'):repair_headline(dict(angle='Coffee',headline=['A']),ask)
  self.assertEqual(len(calls),3)

class FlexibleHeadlineTests(unittest.TestCase):
 def test_three_word_action_and_one_word_benefit_are_reflowed(self):
  from fluency_lessons import repair_headline
  result=repair_headline(dict(angle='Ordering coffee',headline=['BAD']),lambda *args:dict(action='ORDER A COFFEE',benefit='TODAY'))
  self.assertEqual(' '.join(result['headline']),'ORDER A COFFEE TODAY')

class SharedHeadlineLayoutTests(unittest.TestCase):
 def test_generated_six_word_copy_validates_and_renders_without_clipping(self):
  import tempfile,json
  from pathlib import Path
  from PIL import Image,ImageDraw
  from fluency_lessons import repair_headline,validate_package
  from fluency_render import thumbnail,font,headline_font_size,THUMBNAIL_MIN_FONT
  from test_fluency import package
  data=package();data['headline']=['ORDER COFFEE POLITELY','WITH CONFIDENCE TODAY']
  repaired=repair_headline(data,lambda *args:self.fail('Layout must fit existing words'))
  self.assertEqual(' '.join(repaired['headline']),'ORDER COFFEE POLITELY WITH CONFIDENCE TODAY')
  validate_package(repaired)
  repaired.update(level='A2',packaging_version=2)
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'thumbnail.png';thumbnail(repaired,path)
   receipt=json.loads(path.with_suffix('.design.json').read_text())
   draw=ImageDraw.Draw(Image.new('RGB',(1,1)))
   for line,size in zip(repaired['headline'],receipt['font_sizes']):
    self.assertEqual(size,headline_font_size(line));self.assertGreaterEqual(size,THUMBNAIL_MIN_FONT)
    self.assertLessEqual(draw.textbbox((0,0),line,font=font(size,True),anchor='lt')[2],685)
 def test_unreadable_single_word_still_rejected(self):
  from fluency_render import headline_font_size
  with self.assertRaises(ValueError):headline_font_size('W'*50)

class DescriptionCompletionTests(unittest.TestCase):
 def test_missing_learning_terms_added_without_losing_ai_copy(self):
  from fluency_lessons import complete_learning_description,validate_package
  from test_fluency import package
  data=package();data['description']='A practical lesson about ordering coffee politely, with useful phrases for everyday situations. Explore three original conversations and practise speaking with clear examples.'
  result=complete_learning_description(data);validate_package(result)
  self.assertTrue(result['description'].startswith(data['description']))
  self.assertEqual(complete_learning_description(result),result)
  self.assertEqual(result['title'],data['title'])
 def test_unsupported_claim_still_rejected(self):
  from fluency_lessons import complete_learning_description,validate_package
  from test_fluency import package
  data=package();data['description']='Guaranteed instant fluency overnight. '+data['description']
  with self.assertRaises(ValueError):validate_package(complete_learning_description(data))

class TopicHeadlineRepairTests(unittest.TestCase):
 def test_readable_but_unrelated_headline_is_repaired(self):
  from fluency_lessons import repair_headline
  from unittest.mock import Mock
  ask=Mock(return_value=dict(action='ORDER COFFEE',benefit='WITH CONFIDENCE'))
  result=repair_headline(dict(angle='Ordering coffee',headline=['SPEAK WITH','MORE CONFIDENCE']),ask)
  ask.assert_called_once();self.assertIn('COFFEE',' '.join(result['headline']))
 def test_inflected_situation_is_not_falsely_rejected(self):
  from fluency_lessons import situation_words
  self.assertTrue(situation_words('Ordering tickets').intersection(situation_words('ORDER A TICKET')))

class DialogueLineValidationTests(unittest.TestCase):
 def test_word_limits_and_ending_remain_required(self):
  from fluency_lessons import valid_dialogue_line
  self.assertTrue(valid_dialogue_line('Could you please help me find the station?'))
  for text in ['', 'Could you please help me find the station', 'word '*20+'end.', 'Emma: Could you help me find the station?']:
   self.assertFalse(valid_dialogue_line(text))
 def test_decoder_schema_can_request_only_the_bad_line(self):
  from fluency_lessons import dialogue_schema
  schema=dialogue_schema(['line_09'])
  self.assertEqual(schema['properties']['dialogue']['required'],['line_09'])
  self.assertNotIn('pattern',schema['properties']['dialogue']['properties']['line_09'])

class PartialDialogueRepairTests(unittest.TestCase):
 def test_one_bad_line_is_repaired_without_rewriting_valid_turns(self):
  from fluency_lessons import generate_lesson
  from test_fluency import package
  calls=[];pending=''
  def ask(prompt,schema):
   nonlocal pending
   if 'headline' in schema['properties']:return package()
   keys=schema['properties']['dialogue']['required'];calls.append(keys)
   if len(keys)==1:return {'dialogue':{keys[0]:pending}}
   number=prompt.split('Situation ')[1].split(' ')[0]
   lines={key:f'Would you like some coffee in situation {number}?' for key in keys}
   if len(calls)==1:
    pending=lines['line_09'];lines['line_09']='Yes without punctuation'
   return {'dialogue':lines}
  lesson=generate_lesson('2026-12-14',[],ask)
  self.assertEqual(calls[1],['line_09']);self.assertEqual(len(calls),4)
  self.assertTrue(any(t['text']==pending for t in lesson['turns']))

class NaturalDialogueTests(unittest.TestCase):
 def test_expansion_failure_preserves_valid_turns_and_can_recover_later(self):
  from fluency_lessons import generate_lesson
  from test_fluency import package
  attempts={}
  def ask(prompt,schema):
   if 'headline' in schema['properties']:return package()
   number=prompt.split('Situation ')[1].split(' ')[0]
   attempts[number]=attempts.get(number,0)+1
   keys=schema['properties']['dialogue']['required']
   if attempts[number]==1:
    return {'dialogue':{key:('Yes I would like coffee.' if key=='line_16' else f'Can I order coffee number {number}?') for key in keys}}
   # The observed run overwrote good turns with invalid expansion output.
   self.assertIn('Can I order coffee',prompt)
   if attempts[number]<4:return {'dialogue':{key:'Emma: invalid replacement' for key in keys}}
   return {'dialogue':{key:f'Could I please order coffee number {number} today?' for key in keys}}
  lesson=generate_lesson('2026-12-15',[],ask)
  self.assertEqual(list(attempts.values()),[4,4,4])
  self.assertFalse(any('invalid replacement' in turn['text'] for turn in lesson['turns']))

 def test_brief_replies_keep_natural_pacing(self):
  from fluency_lessons import valid_dialogue_line
  for text in ['Yes.', 'No, thanks.', 'Yes, please.', 'That sounds good.']:
   self.assertTrue(valid_dialogue_line(text),text)
 def test_mixed_long_turns_and_brief_replies_need_no_repair(self):
  from fluency_lessons import generate_lesson
  from test_fluency import package
  calls=[]
  def ask(prompt,schema):
   if 'headline' in schema['properties']:return package()
   keys=schema['properties']['dialogue']['required'];calls.append(keys)
   number=prompt.split('Situation ')[1].split(' ')[0]
   return {'dialogue':{key:('Yes, please.' if i in (5,11,15) else f'Could you please explain the coffee choices in situation {number} to me?') for i,key in enumerate(keys)}}
  lesson=generate_lesson('2026-12-15',[],ask)
  self.assertEqual(len(calls),3)
  self.assertTrue(any(turn['text']=='Yes, please.' for turn in lesson['turns']))
 def test_all_one_word_replies_cannot_pass_as_a_full_lesson(self):
  from fluency_lessons import generate_lesson
  from test_fluency import package
  def ask(prompt,schema):
   if 'headline' in schema['properties']:return package()
   return {'dialogue':{key:'Why?' for key in schema['properties']['dialogue']['required']}}
  with self.assertRaisesRegex(ValueError,'dialogue failed'):generate_lesson('2026-12-15',[],ask)
