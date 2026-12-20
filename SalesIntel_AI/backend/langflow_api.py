"""One Langflow request per submission; no automatic retries."""
import json
import os
import requests

def ask_salesintel(payload):
    base = os.getenv("LANGFLOW_URL", "http://127.0.0.1:7860").rstrip("/")
    flow = os.getenv("LANGFLOW_FLOW_ID")
    key = os.getenv("LANGFLOW_API_KEY")
    if not flow or not key:
        raise RuntimeError("Set LANGFLOW_FLOW_ID and LANGFLOW_API_KEY in your terminal.")
    headers = {"Content-Type": "application/json", "x-api-key": key}
    input_value = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    if os.getenv("LANGFLOW_API_VERSION", "v1") == "v2":
        response = requests.post(base + "/api/v2/workflows", headers=headers, json={"flow_id": flow, "input_value": input_value}, timeout=120, allow_redirects=False)
    else:
        response = requests.post(base + "/api/v1/run/" + flow, params={"stream":"false"}, headers=headers, json={"input_value":input_value,"input_type":"chat","output_type":"chat"}, timeout=120, allow_redirects=False)
    response.raise_for_status()
    obj=response.json()
    if os.getenv("LANGFLOW_API_VERSION", "v1") == "v2":
        value=obj["output"]["text"]
    else:
        value=obj["outputs"][0]["outputs"][0]["results"]["message"]["text"]
    if isinstance(value,str):
        value=json.loads(value)
    if not isinstance(value,dict):
        raise ValueError("Expected JSON results from the updated Langflow flow.")
    return value
