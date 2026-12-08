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
   return dict(action='UNNECESSARILY WIDE WORDS',benefit='WITH CONFIDENCE') if len(calls)==1 else dict(action='ORDER COFFEE',benefit='WITH CONFIDENCE')
  result=repair_headline(p,ask)
  self.assertEqual(result['title'],p['title']);self.assertEqual(len(calls),2)
  self.assertIn('UNNECESSARILY WIDE WORDS',calls[1])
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
