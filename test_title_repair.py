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
