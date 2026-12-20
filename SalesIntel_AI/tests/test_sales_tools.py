"""Offline tests for the authored component. Mock Langflow I/O and Exa; no network."""
import csv
import importlib.util
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch, Mock

ROOT=Path(__file__).resolve().parents[1]
class Message:
    def __init__(self,text): self.text=text
class Component: pass
def field(**kwargs): return kwargs

mock_requests=types.ModuleType("requests")
mock_requests.RequestException=type("RequestException",(Exception,),{})
mock_requests.post=Mock()
for key,attrs in {
 "lfx":{}, "lfx.custom":{}, "lfx.custom.custom_component":{},
 "lfx.custom.custom_component.component":{"Component":Component},
 "lfx.io":{"MessageTextInput":field,"Output":field},
 "lfx.schema":{}, "lfx.schema.message":{"Message":Message}
}.items():
    mod=types.ModuleType(key)
    for k,v in attrs.items(): setattr(mod,k,v)
    sys.modules[key]=mod
sys.modules["requests"]=mock_requests
spec=importlib.util.spec_from_file_location("sales_tools",ROOT/"langflow"/"sales_tools.py")
module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)

def rows(file="sample_sales.csv"):
    with (ROOT/"data"/file).open() as f: return list(csv.DictReader(f))

def run(action,months=None,records=None,search=False,market_month=None):
    t=module.SalesAnalysisTools()
    t.request=json.dumps({"question":"INTERNAL PRIVATE TEST","search":search,"rows":rows() if records is None else records})
    t.decision=json.dumps({"action":action,"months":months or [],"market_month":market_month})
    t.references="REF-001 Sales Metrics and Calculation Rules\nREF-002 Sales Analysis and Reporting Guidelines"
    return json.loads(t.run_tools().text)

class Tests(unittest.TestCase):
    def setUp(self): mock_requests.post.reset_mock(side_effect=True,return_value=True)
    def test_monthly(self):
        r=run("monthly_trend")
        self.assertEqual(r["total_revenue"],8800)
        self.assertEqual(r["cancelled_sales"],500)
        self.assertEqual([x["sales"] for x in r["table"]],[3000,2650,3150])
        self.assertEqual(r["table"][1]["change_pct"],-11.67)
        self.assertEqual(r["table"][2]["change_pct"],18.87)
        self.assertEqual(len(r["sources"]),2)
        mock_requests.post.assert_not_called()
    def test_product_decline(self):
        r=run("product_comparison",["2025-09","2025-10"])
        self.assertEqual(r["table"][0]["product"],"Classic Cars")
        self.assertEqual(r["table"][0]["change"],-300)
    def test_changed_data(self):
        r=run("monthly_trend",records=rows("test_sales.csv"))
        self.assertEqual(r["total_revenue"],7500)
        self.assertEqual([x["sales"] for x in r["table"]],[3000,4500])
        self.assertEqual(r["table"][1]["change_pct"],50)
    def test_profit_missing(self):
        self.assertIn("COST",run("profit")["finding"])
    def test_month_missing(self):
        self.assertIn("No records",run("monthly_trend",["2025-12"])["finding"])
    def test_column_missing(self):
        records=rows()
        for r in records: del r["SALES"]
        self.assertIn("Missing required columns: SALES",run("monthly_trend",records=records)["finding"])
    def test_search(self):
        response=Mock()
        response.json.return_value={"results":[{"title":"Census test","url":"https://www.census.gov/","highlights":["Mock public excerpt"]}]}
        mock_requests.post.return_value=response
        with patch.dict(os.environ,{"EXA_API_KEY":"test-only"}):
            r=run("product_comparison",["2025-09","2025-10"],search=True)
        mock_requests.post.assert_called_once()
        query=mock_requests.post.call_args.kwargs["json"]["query"]
        self.assertEqual(query,"U.S. Census Bureau advance monthly retail sales October 2025")
        self.assertNotIn("INTERNAL",query)
        self.assertEqual(r["market_context"]["web_search_requests"],1)
        self.assertEqual(r["table"][0]["change"],-300)
    def test_search_failure(self):
        mock_requests.post.side_effect=mock_requests.RequestException()
        with patch.dict(os.environ,{"EXA_API_KEY":"test-only"}):
            r=run("monthly_trend",search=True)
        self.assertEqual(r["total_revenue"],8800)
        self.assertEqual(r["market_context"]["web_search_requests"],1)
        self.assertIn("unavailable",r["market_context"]["status"])
    def test_no_key(self):
        with patch.dict(os.environ,{"EXA_API_KEY":""}):
            r=run("monthly_trend",search=True)
        self.assertEqual(r["market_context"]["web_search_requests"],0)
        mock_requests.post.assert_not_called()

if __name__=="__main__": unittest.main(verbosity=2)
