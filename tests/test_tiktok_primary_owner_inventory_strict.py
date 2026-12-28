import importlib.util,sys,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("primary",Path(__file__).resolve().parents[1]/"direct-tiktok-publisher"/"tiktok_primary_owner_inventory_strict.py")
m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
def payload(id,more,cursor,caption=""):
 return {"statusCode":0,"itemList":[{"id":id,"author":{"uniqueId":m.ACCOUNT,"secUid":"fixture"},"createTime":123,"desc":caption}],"hasMore":more,"cursor":cursor}
def url(cursor):return "https://www.tiktok.com/api/post/item_list/?secUid=fixture&cursor="+str(cursor)
class Test(unittest.TestCase):
 def test_exact_complete_includes_blank(self):
  a=m.parse_page(url(0),payload("1234567890123456",True,10),"fixture")
  b=m.parse_page(url(10),payload("1234567890123457",False,20,"caption"),"fixture")
  self.assertEqual(len(m.complete_inventory([a,b],2)),2)
  self.assertEqual(m.complete_inventory([a,b],2)[0]["caption"],"")
 def test_partial_or_wrong_count_never_absence(self):
  a=m.parse_page(url(0),payload("1234567890123456",True,10),"fixture")
  with self.assertRaises(m.Stop):m.complete_inventory([a],1)
  b=m.parse_page(url(10),payload("1234567890123457",False,20),"fixture")
  with self.assertRaises(m.Stop):m.complete_inventory([a,b],3)
 def test_wrong_account_recommend_and_cursor(self):
  p=payload("1234567890123456",False,10);p["itemList"][0]["author"]["uniqueId"]="lucasrosalem4"
  with self.assertRaises(m.Stop):m.parse_page(url(0),p,"fixture")
  with self.assertRaises(m.Stop):m.parse_page(url(0).replace("/post/","/recommend/"),payload("1234567890123456",False,10),"fixture")
  with self.assertRaises(m.Stop):m.parse_page(url(0),payload("1234567890123456",True,0),"fixture")
 def test_diagnostic_never_emits_untrusted_exception(self):
  self.assertEqual(m.safe_stop_code(m.Stop("PRIMARY_AUTH_SESSION_MISSING")),"PRIMARY_AUTH_SESSION_MISSING")
  self.assertEqual(m.safe_stop_code(m.Stop("https://secret.example/token")),"UNCLASSIFIED_RUNTIME_ERROR")
  self.assertEqual(m.safe_stop_code(ValueError("PRIMARY_AUTH_SESSION_MISSING")),"UNCLASSIFIED_RUNTIME_ERROR")
  self.assertEqual(m.safe_stop_code(m.Stop("PRIMARY_AUTH_SESSION_MISSING","token")),"UNCLASSIFIED_RUNTIME_ERROR")
if __name__=="__main__":unittest.main()
