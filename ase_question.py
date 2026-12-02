"""Original, independently reviewed ASE-style practice questions; never actual exam items."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
from zoneinfo import ZoneInfo
import requests

ET = ZoneInfo("America/New_York")
CATEGORIES = [
    ("A6", "Electrical/Electronic Systems"),
    ("A8", "Engine Performance"),
    ("L1", "Advanced Engine Performance"),
    ("L3", "Light Duty Hybrid/Electric Vehicle Specialist"),
    ("L4", "Advanced Driver Assistance Systems Specialist"),
]
MODEL = "gpt-5.4-mini"

def api(prompt):
    response = requests.post("https://api.openai.com/v1/responses",
        headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
        json={"model": MODEL, "store": False, "reasoning":{"effort":"low"},
              "max_output_tokens": 3500, "input":prompt,
              "text":{"format":{"type":"json_object"}}},
        timeout=(8,90), allow_redirects=False)
    if not 200 <= response.status_code < 300:
        raise ValueError(f"OpenAI HTTP {response.status_code}")
    data = response.json()
    print("API usage:",json.dumps(data.get("usage",{})))
    if data.get("status") != "completed":
        raise ValueError("OpenAI response incomplete")
    return json.loads("".join(c.get("text","") for o in data.get("output",[])
                              for c in o.get("content",[]) if c.get("type")=="output_text"))

def normalize(text):
    return " ".join(re.findall(r"\w+",text.casefold()))

def fingerprint(text):
    return hashlib.sha256(normalize(text).encode()).hexdigest()

def validate(q):
    if not isinstance(q,dict):
        raise ValueError("Invalid question")
    for k,limit in (("stem",1000),("topic",120),("explanation",1200),("answer",1)):
        if not isinstance(q.get(k),str) or not 0<len(q[k].strip())<=limit:
            raise ValueError("Invalid "+k)
    if q["answer"] not in "ABCD" or len(q["answer"])!=1:
        raise ValueError("Invalid answer")
    options=q.get("options")
    if not isinstance(options,list) or len(options)!=4 or any(not isinstance(x,str) or not 0<len(x.strip())<=220 for x in options):
        raise ValueError("Invalid options")
    if len(set(map(normalize,options)))!=4:
        raise ValueError("Repeated options")
    if sum(bool(re.match(r"\s*replace\b", x, re.I)) for x in options) >= 2:
        raise ValueError("Weak distractors: multiple parts replacement choices")
    if any(re.search(r"\b(?:all|none) of the above\b", x, re.I) for x in options):
        raise ValueError("Weak distractors: all/none of the above")
    return q

def generate_once(category,history,feedback=""):
    recent=[{"topic":r["question"]["topic"],"stem":r["question"]["stem"]} for r in history[-60:]]
    formats = ("interpret measured data", "Technician A / Technician B statements",
               "select the next discriminating test", "identify a fault from conclusive test results",
               "interpret system operation")
    style = formats[(len(history) // len(CATEGORIES) + len(history)) % len(formats)]
    targets = {
        "A6": "voltage drop, loaded circuits, wiring faults, charging, starting, network fundamentals, parasitic draw",
        "A8": "fuel control, ignition, airflow, sensor plausibility, emissions and mechanical engine faults",
        "L1": "integrated powertrain diagnosis, advanced fuel control, waveform interpretation, monitor logic and emissions",
        "L3": "hybrid/EV system operation, isolation concepts, contactors, thermal management, charging and safe low-voltage diagnosis",
        "L4": "ADAS sensor operation, calibration prerequisites, alignment geometry, environmental limitations and diagnostic verification",
    }
    prompt=("Write ONE original ASE-style practice question for experienced independent automotive technicians. "
        "Not copied from an actual exam, study guide or question bank. Category: "+category[0]+" "+category[1]+". "
        "Format for this question: "+style+". Category scope: "+targets[category[0]]+". "
        "Use realistic electrical measurements, scan data, symptoms or a concrete technical scenario. "
        "Prefer diagnostic reasoning over trivia. Specify operating conditions, circuit topology or OEM assumptions whenever necessary. "
        "Use four technically plausible distinct choices of comparable length and specificity. For next-test questions, use competing legitimate diagnostic tests, not three premature replacements. "
        "Never use obvious straw-man distractors, absolute wording as a giveaway, or an option that contradicts itself. "
        "A/B format uses A only, B only, both, neither; each statement must be independently assessable. "
        "Exactly one defensible answer from the stated facts alone. Specify measurement reference, loading, units, circuit configuration and operating state as needed. "
        "Do not invent model-specific DTC definitions, specifications, PIDs, sensor architecture, or calibration requirements; use a hypothetical system with explicit specifications instead. "
        "Do not treat a smooth signal, unloaded voltage, or actuator motion as proof of correct operation under load. "
        "Avoid ambiguous manufacturer-specific claims, unsafe live HV procedures, "
        "and security bypass instructions. Explain why the correct option follows from the evidence and why each alternative is less appropriate. Distinguish a confirmed fault from a hypothesis. "
        "Use a specific topic label such as Loaded ground voltage drop, rather than the broad ASE category. "
        "Avoid repeating the concepts or wording in this history: "+json.dumps(recent)+
        '. Return JSON only with keys stem, topic, options (four strings in A-D order), answer (A/B/C/D), explanation.' + (' Previous attempt was rejected; avoid this flaw: '+feedback if feedback else ''))
    q=validate(api(prompt))
    if any(fingerprint(q["stem"])==fingerprint(r["question"]["stem"]) for r in history):
        raise ValueError("Duplicate question")
    # Separate blind review: reviewer sees options but not the proposed answer.
    review=api("Independently solve and critically review this original automotive practice question. "
        "Check for ambiguous assumptions, electrical/diagnostic errors, unsafe procedures, multiple defensible answers, "
        "and realistic measurements. Solve each alternative independently; reject if a different test is equally defensible. "
        "Check numerical consistency, circuit topology, reference points, DTC definitions and physical causality; reject unsupported OEM-specific details. "
        "Reject obviously weak distractors, contradictory choices, giveaway wording, and explanations that could only be justified by unstated facts. "
        "If there is not exactly one technically defensible answer reject it. "
        "Return JSON only: {\"valid\":true or false,\"answer\":\"A/B/C/D\",\"reason\":\"short reasoning\"}. "
        +json.dumps({"category":category,"stem":q["stem"],"options":q["options"]}))
    if review.get("valid") is not True or review.get("answer")!=q["answer"]:
        reason = str(review.get("reason","No reason supplied"))[:500]
        raise ValueError("Independent answer review failed: "+reason)
    # Review the actual explanation separately, after blind answer agreement.
    explanation_review=api("Audit this proposed answer explanation against the question and established automotive principles. Reject unsupported causal claims, contradictions, numerical errors, or failure to explain why the other options are inferior. Do not assume unspecified vehicle architecture. Return JSON only with valid (boolean) and reason (string). "+json.dumps(q))
    if explanation_review.get("valid") is not True:
        raise ValueError("Independent answer review failed: "+str(explanation_review.get("reason","Explanation rejected"))[:500])
    return q

def generate(category,history):
    feedback=""
    for attempt in range(1,4):
        print(f"Question generation attempt {attempt}/3")
        try:
            question=generate_once(category,history,feedback)
            print("Independent technical review passed")
            return question
        except ValueError as exc:
            # Retry only content validation failures; never retry API transport failures.
            feedback=str(exc)
            if not feedback.startswith(("Independent answer review failed", "Duplicate question", "Invalid question", "Invalid stem", "Invalid topic", "Invalid explanation", "Invalid answer", "Invalid options", "Repeated options", "Weak distractors")):
                raise
            print("Question rejected:",feedback)
    raise ValueError("No question passed technical review after three attempts")


def save(path,state):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state,indent=2,ensure_ascii=False))
    tmp.replace(path)

def deliver(hook,payload):
    # wait=true returns a message ID, rather than merely accepting a request.
    response=requests.post(hook,params={"wait":"true"},json=payload,timeout=20,allow_redirects=False)
    if not 200<=response.status_code<300:
        raise ValueError(f"Discord HTTP {response.status_code}")
    data=response.json()
    if not data.get("id"):
        raise ValueError("Discord message ID missing")
    from delivery_receipt import confirmed
    confirmed()
    return str(data["id"])

def question_payload(record):
    q=record["question"]
    return {"embeds":[{"title":f"ASE Practice Question #{record['number']:03d} | {record['category'][0]}",
        "color":0x2474A5,"description":q["stem"]+"\n\n"+"\n".join(f"**{letter}.** {option}" for letter,option in zip("ABCD",q["options"])),
        "footer":{"text":record["category"][1]+" | Original practice question · Not an official ASE exam item"}}],
        "allowed_mentions":{"parse":[]}}

def poll_payload(record):
    return {"poll":{"question":{"text":f"Question #{record['number']:03d} — Which answer is correct?"},
                    "answers":[{"poll_media":{"text":letter}} for letter in "ABCD"],
                    "duration":8,"allow_multiselect":False,"layout_type":1},
            "allowed_mentions":{"parse":[]}}

def answer_payload(record):
    q=record["question"]
    return {"embeds":[{"title":f"ASE Answer #{record['number']:03d} | {record['category'][0]}",
        "color":0x228B55,"description":f"**Correct answer: {q['answer']}. {q['options']['ABCD'.index(q['answer'])]}**\n\n{q['explanation']}",
        "footer":{"text":"Original ASE-style practice · Independent AI review, not official ASE material"}}],
        "allowed_mentions":{"parse":[]}}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--state",type=Path,required=True)
    p.add_argument("--mode",choices=["question","answer"],required=True)
    p.add_argument("--publish",action="store_true")
    a=p.parse_args()
    today=datetime.now(ET).date().isoformat()
    state=json.loads(a.state.read_text()) if a.state.exists() else {"records":[]}
    history=state["records"]
    record=next((r for r in history if r["date"]==today),None)
    summary=[]
    delivered=0
    status="Not attempted"
    try:
        if a.mode=="question":
            if record and record.get("question_id") and (record.get("poll_id") or not record.get("split_poll")):
                status="Already posted — duplicate suppressed"
                summary.append("Today's question already posted; duplicate suppressed.")
                return
            if record is None:
                category=CATEGORIES[len(history)%len(CATEGORIES)]
                q=generate(category,history)
                record={"date":today,"number":len(history)+1,"category":category,"question":q,"split_poll":True}
                if a.publish:
                    history.append(record)
                    save(a.state,state)
            payload=question_payload(record)
            summary.extend([f"Category: {record['category'][0]}",record["question"]["stem"],
                            *[f"{l}. {v}" for l,v in zip("ABCD",record["question"]["options"])]])
        else:
            if not record or not record.get("question_id"):
                status="Skipped — no confirmed question"
                summary.append("No confirmed question today; answer not posted.")
                return
            if record.get("answer_id"):
                status="Already posted — duplicate suppressed"
                summary.append("Today's answer already posted; duplicate suppressed.")
                return
            payload=answer_payload(record)
            summary.append(f"Answer to question #{record['number']:03d}")
        if not a.publish:
            status="Preview only"
            summary.append("Preview only — no Discord delivery.")
            return
        hook=os.environ["ASE_DISCORD_WEBHOOK_URL"]
        messages=[(a.mode,payload)]
        if a.mode=="question":
            record["split_poll"]=True
            messages.append(("poll",poll_payload(record)))
        for kind,body in messages:
            key=kind+"_id"
            pending=kind+"_pending"
            if record.get(key):
                continue
            # Never blindly repeat a message whose delivery is ambiguous.
            if record.get(pending):
                raise ValueError("Previous "+kind+" delivery ambiguous; check Discord before retrying")
            record[pending]=True
            save(a.state,state)
            status="Delivery not confirmed: "+kind
            message_id=deliver(hook,body)
            delivered+=1
            record[key]=message_id
            record.pop(pending,None)
            save(a.state,state)
            summary.append("Confirmed Discord "+kind+" delivery: "+message_id)
        status="Confirmed Discord delivery"
    except Exception as exc:
        if status == "Not attempted":
            status="Failed before delivery: "+type(exc).__name__
            if isinstance(exc,ValueError):
                summary.append(str(exc)[:500])
        raise
    finally:
        text="\n\n".join(summary)
        print(text)
        path=os.environ.get("GITHUB_STEP_SUMMARY")
        if path:
            with open(path,"a",encoding="utf-8") as out:
                print("## ASE Question of the Day — Run summary",file=out)
                print("\n| Metric | Result |\n|---|---|",file=out)
                rows=[("Eastern date",today),("Mode",a.mode),
                      ("Publishing enabled","Yes" if a.publish else "No"),
                      ("Status",status),("Messages confirmed this run",delivered),
                      ("Question posted today","Yes" if record and record.get("question_id") else "No"),
                      ("Answer posted today","Yes" if record and record.get("answer_id") else "No"),
                      ("Separate voting poll posted","Yes" if record and record.get("poll_id") else ("Combined with question (legacy)" if record and record.get("question_id") and not record.get("split_poll") else "No")),
                      ("Questions posted in history",sum(bool(r.get("question_id")) for r in history))]
                if record:
                    rows.extend([("Question number",record["number"]),("ASE category",record["category"][0]),
                                 ("Independent AI review","Passed"),("Discord message ID",record.get(a.mode+"_id","—"))])
                for label,value in rows:
                    print(f"| {label} | {value} |",file=out)
                if record:
                    q=record["question"]
                    print("\n### Practice question\n\n"+q["stem"],file=out)
                    for letter,option in zip("ABCD",q["options"]):
                        print(f"- **{letter}.** {option}",file=out)
                    if record.get("answer_id"):
                        print("\n### Revealed answer\n\n"+q["answer"]+". "+q["options"]["ABCD".index(q["answer"])],file=out)
                        print("\n"+q["explanation"],file=out)
                if summary:
                    print("\n### Run notes\n\n"+"\n\n".join(summary),file=out)

if __name__=="__main__":
    main()
