import json
import os
import re
import calendar
from datetime import date
from decimal import Decimal, InvalidOperation
import requests
from lfx.custom.custom_component.component import Component
from lfx.io import MessageTextInput, Output
from lfx.schema.message import Message

class SalesAnalysisTools(Component):
    display_name = "Sales Analysis Tools"
    description = "Validate model action; calculate from uploaded rows; optionally search Exa once."
    icon = "Calculator"
    name = "SalesAnalysisTools"
    inputs = [
        MessageTextInput(name="request", display_name="Form Request", required=True),
        MessageTextInput(name="decision", display_name="Model Decision", required=True),
        MessageTextInput(name="references", display_name="Retrieved References", required=True),
    ]
    outputs = [Output(display_name="Result JSON", name="result", method="run_tools")]

    def as_text(self, value):
        return str(getattr(value, "text", value) or "")

    def read_decision(self, raw):
        raw = self.as_text(raw).strip()
        if raw.startswith("```"):
            raw = re.sub(r"^\x60{3}(?:json)?\s*|\s*\x60{3}$", "", raw, flags=re.I)
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError("Model decision must be an object.")
        if result.get("action") not in ("monthly_trend", "product_comparison", "total_revenue", "rules", "profit", "unsupported"):
            raise ValueError("The model did not select a supported action.")
        months = result.get("months", [])
        if not isinstance(months, list) or len(months) > 24:
            raise ValueError("Invalid selected months.")
        for month in months:
            if not isinstance(month, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
                raise ValueError("Please provide months in YYYY-MM format.")
        result["months"] = sorted(set(months))
        return result

    def money(self, value):
        return float(value.quantize(Decimal("0.01")))

    def pct(self, before, after):
        return None if before == 0 else round(float((after-before)/before*100), 2)

    def month_name(self, month):
        year, part = month.split("-")
        return f"{calendar.month_name[int(part)]} {year}"

    def read_rows(self, payload):
        raw = payload.get("rows")
        if not isinstance(raw, list) or not raw:
            raise ValueError("Upload a non-empty CSV with ORDERDATE, PRODUCTLINE, SALES and STATUS.")
        if len(raw) > 5000:
            raise ValueError("The demo supports up to 5,000 CSV rows.")
        needed = {"ORDERDATE", "PRODUCTLINE", "SALES", "STATUS"}
        rows = []
        for index, original in enumerate(raw, 1):
            if not isinstance(original, dict):
                raise ValueError(f"Invalid row {index}.")
            row = {str(k).strip().upper(): v for k, v in original.items()}
            missing = needed - row.keys()
            if missing:
                raise ValueError("Missing required columns: " + ", ".join(sorted(missing)))
            try:
                month = date.fromisoformat(str(row["ORDERDATE"])[:10]).strftime("%Y-%m")
                sales = Decimal(str(row["SALES"]))
                if not sales.is_finite():
                    raise ValueError()
                product = str(row["PRODUCTLINE"]).strip()
                status = str(row["STATUS"]).strip().lower()
                if not product or not status or row["PRODUCTLINE"] is None or row["STATUS"] is None:
                    raise ValueError()
            except (ValueError, TypeError, InvalidOperation):
                raise ValueError(f"Invalid date, sales amount, product or status in row {index}.")
            rows.append((month, product, sales, status, row))
        return rows

    def calculate(self, payload, decision):
        action = decision["action"]
        if action == "rules":
            return {"action":action,"finding":"Only Shipped orders are included; cancelled and all other statuses are excluded. Monthly totals use ORDERDATE; variance is current minus previous; percentage change is N/A when the previous amount is zero.","table":[],"rule":"REF-001 sections 1–6; REF-002 sections 1–3"}
        if action == "unsupported":
            raise ValueError("Please ask about shipped sales, monthly trends, product lines, profit or sales rules.")
        rows = self.read_rows(payload)
        available = sorted({r[0] for r in rows})
        requested = decision["months"]
        absent = [m for m in requested if m not in available]
        if absent:
            raise ValueError("No records for " + ", ".join(absent) + ". Available months: " + ", ".join(available))
        selected = requested or available
        shipped = [r for r in rows if r[3]=="shipped" and r[0] in selected]
        zero = Decimal(0)
        month_total = {m:sum((r[2] for r in shipped if r[0]==m),zero) for m in selected}
        total = sum(month_total.values(),zero)
        cancelled = sum((r[2] for r in rows if r[3]=="cancelled" and r[0] in selected),zero)
        result = {"action":action,"months":selected,"total_revenue":self.money(total),"cancelled_sales":self.money(cancelled),"rule":"REF-001 sections 1–7; REF-002 sections 1–4","table":[]}
        if action == "profit":
            if any("COST" not in r[4] for r in rows):
                raise ValueError("Profit cannot be calculated: the CSV is missing the COST column (total cost per order).")
            try:
                profit = sum((r[2]-Decimal(str(r[4]["COST"])) for r in shipped),zero)
                if not profit.is_finite(): raise ValueError()
            except (InvalidOperation,ValueError,TypeError):
                raise ValueError("Profit requires valid numeric COST amounts.")
            result["finding"] = f"Shipped sales minus order cost: USD {self.money(profit):,.2f}."
            result["table"] = [{"profit":self.money(profit)}]
        elif action in ("monthly_trend","total_revenue"):
            prev = None
            for m, val in month_total.items():
                result["table"].append({"month":m,"sales":self.money(val),"change":None if prev is None else self.money(val-prev),"change_pct":None if prev is None else self.pct(prev,val)})
                prev = val
            best = max(month_total,key=month_total.get)
            result["finding"] = f"Shipped revenue is USD {self.money(total):,.2f}. Highest selected month: {best} (USD {self.money(month_total[best]):,.2f}). Cancelled sales excluded: USD {self.money(cancelled):,.2f}."
        else:
            if len(selected) < 2:
                raise ValueError("Product comparison needs at least two months.")
            before, after = selected[0], selected[-1]
            result["comparison_months"] = [before,after]
            products = sorted({r[1] for r in rows if r[0] in (before,after)})
            for p in products:
                a = sum((r[2] for r in shipped if r[0]==before and r[1]==p),zero)
                b = sum((r[2] for r in shipped if r[0]==after and r[1]==p),zero)
                result["table"].append({"product":p,before:self.money(a),after:self.money(b),"change":self.money(b-a),"change_pct":self.pct(a,b)})
            result["table"].sort(key=lambda row:(row["change"],row["product"]))
            if result["table"] and result["table"][0]["change"] < 0:
                lowest=result["table"][0]["change"]
                names=", ".join(r["product"] for r in result["table"] if r["change"]==lowest)
                result["finding"]=f"{names} had the largest shipped sales decline: USD {abs(lowest):,.2f}, from {before} to {after}."
            else:
                result["finding"]=f"No product line declined from {before} to {after}."
        return result

    def market_search(self,payload,decision,result):
        market={"status":"Search not requested","web_search_requests":0,"sources":[]}
        if payload.get("search") is not True:
            return market
        key=os.getenv("EXA_API_KEY")
        if not key:
            market["status"]="Search unavailable: EXA_API_KEY not configured."
            return market
        # Construct only public terms; never forward the user's internal question or rows.
        month=decision.get("market_month")
        if not isinstance(month,str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])",month):
            months=result.get("months",[])
            month=months[-1] if months else None
        if not month:
            market["status"]="Specify a month for external market search."
            return market
        query=f"U.S. Census Bureau advance monthly retail sales {self.month_name(month)}"
        market["query"]=query
        market["web_search_requests"]=1
        try:
            response=requests.post("https://api.exa.ai/search",headers={"x-api-key":key,"Content-Type":"application/json"},json={"query":query,"type":"lite","numResults":3,"contents":{"highlights":True}},timeout=30,allow_redirects=False)
            response.raise_for_status()
            for item in response.json().get("results",[])[:3]:
                url=str(item.get("url",""))
                if url.startswith(("https://","http://")):
                    market["sources"].append({"title":str(item.get("title","")),"url":url,"excerpt":" ".join(item.get("highlights") or [])[:2000]})
            market["status"]="Search completed" if market["sources"] else "No sources returned"
        except (requests.RequestException, ValueError, TypeError, AttributeError):
            market["status"]="Search unavailable; internal calculations remain valid."
        return market

    def run_tools(self) -> Message:
        context=self.as_text(self.references)
        result={"status":"ok","sources":[],"market_context":{"status":"Search not requested","web_search_requests":0,"sources":[]}}
        titles={"REF-001":"Sales Metrics and Calculation Rules","REF-002":"Sales Analysis and Reporting Guidelines"}
        for ref,title in titles.items():
            if ref in context or title.lower() in context.lower():
                result["sources"].append({"id":ref,"title":title})
        result["retrieved_excerpts"]=context[:6000]
        try:
            payload=json.loads(self.as_text(self.request))
            if not isinstance(payload,dict) or not isinstance(payload.get("question"),str):
                raise ValueError("Send a JSON request with question, search and CSV rows.")
            decision=self.read_decision(self.decision)
            result.update(self.calculate(payload,decision))
            result["market_context"]=self.market_search(payload,decision,result)
        except (ValueError,TypeError,KeyError,InvalidOperation) as exc:
            result["status"]="error"
            result["finding"]=str(exc)
        self.status=result
        return Message(text=json.dumps(result,ensure_ascii=False,allow_nan=False))
