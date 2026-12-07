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
  result=repair_headline(p,lambda *args:dict(benefit='ORDER COFFEE WITH CONFIDENCE'))
  self.assertEqual(' '.join(result['headline']),'ORDER COFFEE WITH CONFIDENCE')
