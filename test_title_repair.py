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
