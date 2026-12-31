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

NOVELTY_WINDOW = 30

def history_context(history):
    """Compare across ASE categories, including the actual correct answer."""
    return [
        {"topic": q["topic"], "stem": q["stem"],
         "correct_choice": q["options"]["ABCD".index(q["answer"])]}
        for r in history[-NOVELTY_WINDOW:] for q in [r["question"]]
    ]


def concept_family(q):
    """Conservative deterministic guard for recurring high-overlap concepts.

    The independent semantic review handles other paraphrases for live items.
    """
    topic = normalize(q["topic"])
    text = normalize(q["stem"])
    trim_topic = "fuel trim" in topic or "fuel correction" in topic
    trim_pattern = re.search(
        r"\b(?:fuel trims?|stft|ltft|fuel correction)\b.{0,80}\b"
        r"(?:normaliz\w*|drops? to|falls? to|returns? (?:to |near )?|near zero)\b", text)
    if (trim_topic or trim_pattern) and "idle" in text and (
            re.search(r"\brpm\b", text) or "no load" in text):
        return "fuel-trim-idle-versus-speed"
    if ("camera" in topic or "camera" in text) and (
            "thrust angle" in text or "thrust line" in text):
        return "camera-calibration-thrust-geometry"
    if ("voltage drop" in topic or "voltage drop" in text) and (
            "load" in text or "cranking" in text or "operating" in text):
        return "loaded-voltage-drop"
    if "egr flow" in topic and ("command" in text or "commanded" in text):
        return "egr-commanded-flow-verification"
    return ""


def stem_tokens(text):
    # Ignore substituted numeric values and common question boilerplate.
    return {w for w in normalize(text).split() if not w.isdigit() and len(w) > 2
            and w not in {"the", "and", "with", "for", "which", "what", "from", "that",
                          "this", "technician", "says", "correct" }}


def novelty_conflict(q, history):
    for r in history:
        if fingerprint(q["stem"]) == fingerprint(r["question"]["stem"]):
            return "identical stem"
    topic = normalize(q["topic"])
    family = concept_family(q)
    tokens = stem_tokens(q["stem"])
    for r in reversed(history[-NOVELTY_WINDOW:]):
        old = r["question"]
        if topic == normalize(old["topic"]):
            return "recent topic: " + old["topic"]
        if family and family == concept_family(old):
            return "recent diagnostic concept: " + old["topic"]
        prior = stem_tokens(old["stem"])
        if len(tokens & prior) >= 8 and len(tokens & prior) / len(tokens | prior) >= 0.70:
            return "near-identical recent scenario: " + old["topic"]
    return ""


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
    recent=history_context(history)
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
    # Rotate lengths independently of the five-category cycle: 6 short, 3 medium, 1 advanced per ten.
    length_plan = [(20,50),(50,80),(20,50),(20,50),(80,150),(20,50),(50,80),(20,50),(50,80),(20,50)]
    low, high = length_plan[(len(history) % 10 + len(history)//10) % len(length_plan)]
    prompt=("Write ONE original ASE-style practice question for experienced independent automotive technicians. "
        "Not copied from an actual exam, study guide or question bank. Category: "+category[0]+" "+category[1]+". "
        "Format for this question: "+style+". Category scope: "+targets[category[0]]+". "
        f"Target {low}-{high} words in the complete question stem, including Technician A/B statements and the question itself, excluding answer choices. Never exceed {high} words. "
        "Match the concise style of public ASE sample questions without copying them. Test technical reasoning, not reading endurance. Include only facts necessary to distinguish the answer; omit redundant normal readings, background, and repeated qualifications. Use short direct sentences and compact A/B statements. Do not add filler to reach the target minimum. Preserve any essential specifications or assumptions. "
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
        "Select a genuinely different diagnostic principle from ALL recent entries, even across ASE categories. Do not reuse the same fault inference, test result pattern, or measurement-to-conclusion reasoning with changed numbers, vehicle, wording, or answer format. Intentionally select a different subsystem or materially different skill; broad category overlap is fine. Recent question history including correct answers: "+json.dumps(recent)+
        '. Return JSON only with keys stem, topic, options (four strings in A-D order), answer (A/B/C/D), explanation.' + (' Previous attempt was rejected; avoid this flaw: '+feedback if feedback else ''))
    q=validate(api(prompt))
    if len(q["stem"].split()) > high:
        raise ValueError(f"Invalid stem: exceeds {high}-word limit; remove nonessential details")
    conflict = novelty_conflict(q, history)
    if conflict:
        raise ValueError("Duplicate question: " + conflict)
    # Separate blind review: reviewer sees options but not the proposed answer.
    review=api("Independently solve and critically review this original automotive practice question. "
        "Check for ambiguous assumptions, electrical/diagnostic errors, unsafe procedures, multiple defensible answers, "
        "and realistic measurements. Reject unnecessary scenario details, redundant readings or wordy phrasing that do not contribute to solving the question. Do not reject essential diagnostic facts. Solve each alternative independently; reject if a different test is equally defensible. "
        "Check numerical consistency, circuit topology, reference points, DTC definitions and physical causality; reject unsupported OEM-specific details. "
        "Reject obviously weak distractors, contradictory choices, giveaway wording, and explanations that could only be justified by unstated facts. "
        "If there is not exactly one technically defensible answer reject it. "
        "Return JSON only: {\"valid\":true or false,\"answer\":\"A/B/C/D\",\"reason\":\"short reasoning\"}. "
        +json.dumps({"category":category,"stem":q["stem"],"options":q["options"]}))
    if review.get("valid") is not True or review.get("answer")!=q["answer"]:
        reason = str(review.get("reason","No reason supplied"))[:500]
        raise ValueError("Independent answer review failed: "+reason)
    # Review the actual explanation separately, after blind answer agreement.
    explanation_review=api("Audit this proposed answer explanation against the question and established automotive principles. Reject unsupported causal claims, contradictions, numerical errors, or failure to explain why the other options are inferior. Do not assume unspecified vehicle architecture. Independently compare the underlying diagnostic skill, evidence pattern and conclusion against ALL recent questions, regardless of ASE category. Reject paraphrases and changes only to numbers, vehicle, answer order or Technician A/B format. Broad subject overlap is acceptable only if the diagnostic reasoning tested is materially different. For example, positive idle fuel trims that normalize at higher RPM and imply an intake leak are the same concept even for different engines or banks. Return JSON only with valid (boolean), novel (boolean, true only if materially distinct from history), and reason (string). "+json.dumps({"candidate":q,"recent_history":recent}))
    if explanation_review.get("valid") is not True:
        raise ValueError("Independent answer review failed: "+str(explanation_review.get("reason","Explanation rejected"))[:500])
    if recent and explanation_review.get("novel") is not True:
        raise ValueError("Duplicate question: independent novelty review rejected: "+str(explanation_review.get("reason","Same underlying concept"))[:500])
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


# Original reserve items authored and checked against the stated physical assumptions.
# These are not represented as having passed the separate live AI review calls.
RESERVE = json.loads("{\"A6\":[{\"topic\":\"Loaded circuit resistance\",\"stem\":\"A 12 V lamp circuit draws 4 A. With the lamp operating, voltage drop across its supply wire is 2.0 V and across its ground wire is 0.1 V. What is the effective resistance of the supply wire at this operating point?\",\"options\":[\"0.025 Ω\",\"0.50 Ω\",\"2.0 Ω\",\"3.0 Ω\"],\"answer\":\"B\",\"explanation\":\"R = V/I = 2.0/4 = 0.50 Ω. 0.025 Ω is the ground wire resistance; 2.0 is the supply voltage drop, not resistance; 3.0 Ω would correspond to 12 V at 4 A.\"},{\"topic\":\"CAN termination\",\"stem\":\"An isolated, de-energized CAN bus has exactly two specified 120 Ω terminating resistors in parallel. With all other paths assumed negligible, what resistance should be measured across CAN-H and CAN-L if one terminator is open?\",\"options\":[\"30 Ω\",\"60 Ω\",\"120 Ω\",\"240 Ω\"],\"answer\":\"C\",\"explanation\":\"Only one 120 Ω path remains. Two intact parallel resistors yield 60 Ω; 30 Ω would require more parallel conductance, and 240 Ω represents two resistors in series.\"}],\"A8\":[{\"topic\":\"Fuel trim operating conditions\",\"stem\":\"A gasoline engine uses MAF-based fueling and closed-loop control. Both banks show +22% combined fuel correction at hot idle and +3% at 2500 rpm no load. Which hypothesis best fits this pattern, without yet proving the fault?\",\"options\":[\"Unmetered intake air downstream of the MAF\",\"A proportional MAF underreporting error at both operating points\",\"A constant proportional injector flow reduction\",\"Excessive fuel pressure throughout the operating range\"],\"answer\":\"A\",\"explanation\":\"A fixed vacuum leak is a larger fraction of total airflow at idle. Proportional MAF or injector errors would tend to persist across the two points under the stated assumptions. Excessive fuel pressure tends to cause negative corrections. Confirm the leak with further testing.\"},{\"topic\":\"Injector command versus current\",\"stem\":\"On a conventional saturated port injector circuit, the injector has battery voltage at its supply terminal and the PCM pulls its control terminal near ground for the expected pulse duration. A verified current clamp shows zero current through that injector during the pulse. Which condition is consistent with all observations?\",\"options\":[\"Excessive injector fuel flow\",\"A shorted injector winding with low resistance\",\"An open injector winding\",\"A mechanically stuck injector with an electrically intact winding\"],\"answer\":\"C\",\"explanation\":\"An open winding can have voltage across its terminals without current. Excessive flow and a mechanically stuck injector do not by themselves interrupt winding current; a low-resistance short would tend to increase current while voltage is applied.\"}],\"L1\":[{\"topic\":\"Catalyst oxygen storage\",\"stem\":\"A hypothetical gasoline engine is at operating temperature with closed-loop fueling and no exhaust leaks. During a specified rich-to-lean transition, a verified upstream sensor changes immediately while the verified downstream sensor changes after a delay. What physical property of the catalyst primarily accounts for this delay under the stated conditions?\",\"options\":[\"Fuel injector electrical inductance\",\"Oxygen storage capacity\",\"Crankshaft speed variation\",\"Intake manifold volume\"],\"answer\":\"B\",\"explanation\":\"The catalyst releases or stores oxygen during mixture transitions, delaying the downstream response. Injector inductance, crankshaft variation and intake volume do not explain the downstream-only delay once the upstream change has occurred.\"},{\"topic\":\"Relative contribution evidence\",\"stem\":\"A gasoline engine has a steady cylinder 3 misfire. A verified compression test shows 70 psi on cylinder 3 and 180 psi on each other cylinder. With cylinder 3 at compression TDC and both valves commanded closed, a leak-down test produces substantial airflow at the tailpipe. Which leakage path is indicated?\",\"options\":[\"Intake valve sealing surface\",\"Piston ring sealing surface\",\"Cylinder-to-coolant passage\",\"Exhaust valve sealing surface\"],\"answer\":\"D\",\"explanation\":\"Air escaping through the tailpipe indicates leakage into the exhaust path, consistent with exhaust valve sealing loss. Intake valve leakage exits the intake, ring leakage enters the crankcase, and a coolant passage leak enters the cooling system.\"}],\"L3\":[{\"topic\":\"Precharge circuit operation\",\"stem\":\"In a hypothetical EV, a precharge resistor connects the traction battery to an initially discharged inverter DC-link capacitor before the main contactor closes. What is the resistor's primary function?\",\"options\":[\"Limit initial capacitor charging current\",\"Increase steady-state traction motor torque\",\"Balance individual battery cell voltages\",\"Provide galvanic isolation between battery and inverter\"],\"answer\":\"A\",\"explanation\":\"The series resistor limits capacitor inrush during precharge. It does not increase torque, balance individual cells or provide galvanic isolation because it is a conductive connection.\"},{\"topic\":\"Battery cell voltage under load\",\"stem\":\"A hypothetical series-connected traction battery has identical cells at the same temperature and state of charge. At rest all cell voltages match; under a verified identical discharge current, one cell shows a substantially larger immediate voltage drop than the others. Sense wiring is verified and polarization effects are excluded for this comparison. Which property is indicated?\",\"options\":[\"Lower cell internal resistance\",\"Higher cell internal resistance\",\"Higher pack current through only that cell\",\"Higher resting open-circuit voltage\"],\"answer\":\"B\",\"explanation\":\"The immediate voltage drop at the same current is proportional to effective internal resistance. Series cells carry the same current; lower resistance would give a smaller drop, and resting voltage was equal.\"}],\"L4\":[{\"topic\":\"Radar mounting geometry\",\"stem\":\"A hypothetical forward radar is mounted on a rigid bracket. Its specified yaw alignment is zero relative to the vehicle thrust line. After bracket damage the radar points 2 degrees left, although wheel alignment is within specification. Which physical condition must be corrected before performing the specified calibration?\",\"options\":[\"Rear axle thrust angle despite its verified specification\",\"Radar supply voltage despite no electrical evidence\",\"Radar bracket orientation relative to the thrust line\",\"Camera focal length\"],\"answer\":\"C\",\"explanation\":\"The radar mounting orientation is outside the stated requirement. Wheel alignment is already within specification, and neither supply voltage nor camera optics corrects the physical radar yaw error.\"},{\"topic\":\"Camera calibration prerequisites\",\"stem\":\"A hypothetical forward camera static calibration requires a level vehicle and a target centered on the vehicle thrust line at a specified distance. A technician discovers the target is centered on the body but offset from the measured thrust line. Which action satisfies the stated calibration requirement?\",\"options\":[\"Use the body centerline because the target distance is correct\",\"Adjust the target distance to compensate for lateral offset\",\"Accept the offset if no DTC is present\",\"Reposition the target on the measured thrust line at the specified distance\"],\"answer\":\"D\",\"explanation\":\"The stated procedure requires both thrust-line centering and distance. Body centering may differ, changing distance does not correct lateral offset, and absence of a DTC does not establish correct setup.\"}]}")

# Additional distinct reserve concepts for periods when live review is unavailable.
for _category, _item in json.loads("{\"A6\":{\"topic\":\"Series resistance and open circuit\",\"stem\":\"Two 6 Ω resistors are connected in series across an ideal 12 V supply. One resistor opens. What current flows through the remaining resistor?\",\"options\":[\"0 A\",\"1 A\",\"2 A\",\"4 A\"],\"answer\":\"A\",\"explanation\":\"An open in a series path stops current through both components. The other values require a complete conductive path; the intact resistor alone cannot complete the circuit.\"},\"A8\":{\"topic\":\"Crankshaft position sensor waveform\",\"stem\":\"A hypothetical engine uses a two-wire variable-reluctance crankshaft sensor. During cranking, its sinusoidal signal frequency doubles while the number of reluctor teeth remains unchanged. What changed?\",\"options\":[\"The reluctor air gap doubled\",\"The crankshaft speed doubled\",\"The sensor winding resistance doubled\",\"The ignition coil current doubled\"],\"answer\":\"B\",\"explanation\":\"Each tooth produces a repeating signal as it passes the sensor. With tooth count fixed, frequency is proportional to crankshaft speed. Air gap and winding resistance may affect amplitude, and coil current does not set this frequency.\"},\"L1\":{\"topic\":\"EGR flow verification\",\"stem\":\"On a hypothetical gasoline engine at constant throttle and speed, a verified MAP sensor shows no manifold pressure change when a commanded EGR valve opens. The valve-position sensor confirms travel. Which test best distinguishes a blocked EGR flow path from a correctly flowing system?\",\"options\":[\"Measure the oxygen sensor heater resistance\",\"Measure ignition coil primary resistance\",\"Measure actual EGR differential pressure or flow using the specified procedure\",\"Measure fuel tank pressure with the purge valve closed\"],\"answer\":\"C\",\"explanation\":\"A flow-sensitive measurement tests whether exhaust gas actually reaches the intake; valve travel alone does not prove flow. The ignition, oxygen sensor heater and fuel tank checks do not directly evaluate EGR flow.\"},\"L3\":{\"topic\":\"Regenerative braking limitation\",\"stem\":\"A hypothetical EV limits regenerative braking when the traction battery reaches its upper state-of-charge limit. The friction brakes operate normally. Why does the controller reduce regeneration?\",\"options\":[\"To eliminate all inverter switching losses\",\"To increase the battery's internal resistance\",\"To prevent the brake pedal from moving\",\"To avoid charging the battery beyond its permitted limit\"],\"answer\":\"D\",\"explanation\":\"Regeneration returns energy to the battery, so the controller limits it when the battery cannot safely accept more charge. The other options do not explain this charge-acceptance constraint.\"},\"L4\":{\"topic\":\"Ultrasonic sensor acoustic interference\",\"stem\":\"A hypothetical ultrasonic parking sensor reports an obstacle on a dry, empty test surface. A nearby ultrasonic source is switched off and the false detection stops repeatedly. Which explanation is best supported?\",\"options\":[\"Acoustic interference at the sensor receiver\",\"A permanently open sensor supply circuit\",\"Incorrect vehicle thrust angle\",\"A mechanical fault in the steering rack\"],\"answer\":\"A\",\"explanation\":\"The repeatable response to the nearby sound source supports acoustic interference with the transmitted or reflected ranging signals. The other conditions would not be expected to follow switching the external sound source on and off.\"}}").items():
    RESERVE[_category].append(_item)

# Additional original L3 reserve items; keep stems within the short-question limit.
L3_ADDITIONAL_RESERVE = [{'topic': 'Low-voltage energy conversion',
  'stem': "In READY, an EV's traction battery is supplying power but its 12 V system remains at "
          '11.8 V with electrical loads operating. The design requires 13.8–14.5 V in READY. Which '
          'subsystem should be investigated for insufficient low-voltage charging?',
  'options': ['Onboard AC charger conversion stage',
              'High-voltage to low-voltage DC/DC converter',
              'Traction inverter motor output stage',
              'Battery cell balancing circuit'],
  'answer': 'B',
  'explanation': 'The DC/DC converter supplies the regulated low-voltage bus from the traction '
                 'battery in READY. The AC charger converts external AC, the traction inverter '
                 'controls the motor, and cell balancing manages relative cell charge.'},
 {'topic': 'High-voltage interlock monitoring',
  'stem': 'An EV reports an open high-voltage interlock loop before READY is requested. In this '
          'design, the low-voltage loop monitors the seating of HV connectors and service covers. '
          'Why does the controller inhibit contactor closure?',
  'options': ['A monitored connector or cover may not be secured',
              'The DC-link voltage may be rising too slowly',
              'A main contactor may have excessive contact resistance',
              'The battery current sensor may be offset'],
  'answer': 'A',
  'explanation': 'An open interlock indicates loss of continuity in the connector/cover monitoring '
                 'loop, which may reflect an unsecured component or a loop circuit fault. It does '
                 'not establish a precharge, contact resistance, or current sensor fault.'},
 {'topic': 'Three-phase inverter conversion',
  'stem': 'An EV traction battery supplies DC power. During motoring, which device controls the '
          'frequency and magnitude of three-phase current supplied to the AC traction motor?',
  'options': ['Battery pack contactors',
              'Onboard AC charger',
              'Low-voltage DC/DC converter',
              'Traction inverter'],
  'answer': 'D',
  'explanation': 'The traction inverter switches DC into controlled three-phase AC to regulate '
                 'motor operation. Contactors connect and disconnect circuits; the AC charger and '
                 'low-voltage converter supply other conversion functions.'},
 {'topic': 'AC charge pilot current limit',
  'stem': 'An EV connected to an AC charging station receives a control pilot indicating 16 A is '
          'available. The onboard charger can accept 32 A and other limits are inactive. What is '
          'the maximum AC current the vehicle should draw?',
  'options': ['8 A', '12 A', '16 A', '32 A'],
  'answer': 'C',
  'explanation': 'The vehicle must respect the advertised 16 A supply limit, even though its '
                 'charger can accept 32 A. The lower ratings are not required by the stated '
                 'limits, and 32 A exceeds the advertised availability.'},
 {'topic': 'Electric transmission lubrication pump',
  'stem': 'A hybrid transmission has an auxiliary electric oil pump specified to maintain '
          'hydraulic pressure while the engine is stopped. Which function can this pump provide '
          'during an automatic engine stop?',
  'options': ['Maintain torque converter lockup at all speeds',
              'Maintain transmission lubrication or hydraulic pressure',
              "Increase the transmission's final-drive ratio",
              'Supply transmission oil pressure to the engine lubrication circuit'],
  'answer': 'B',
  'explanation': 'The specified auxiliary pump maintains transmission lubrication or pressure '
                 'without engine rotation. It does not guarantee converter lockup, change '
                 'final-drive gearing, or supply the separate engine lubrication circuit.'},
 {'topic': 'Battery capacity estimation',
  'stem': 'A battery capacity test discharges an EV battery from full charge to the specified '
          'lower cutoff. A verified energy meter records 48 kWh; new usable capacity under the '
          'same conditions was 60 kWh. What percentage of new usable capacity remains?',
  'options': ['60%', '75%', '80%', '125%'],
  'answer': 'C',
  'explanation': '48 divided by 60 equals 0.80, or 80%. 60% and 75% underestimate the ratio; 125% '
                 'reverses the division. This is usable energy capacity under the stated test '
                 'conditions, not an overall health assessment.'},
 {'topic': 'DC fast charging architecture',
  'stem': 'An EV uses an onboard AC charger and a separate DC fast-charge path. AC charging fails '
          'but DC fast charging works normally. Which component converts external AC to '
          'battery-compatible DC during AC charging?',
  'options': ['Traction motor inverter',
              'Low-voltage DC/DC converter',
              'Battery isolation monitor',
              'Onboard AC charger'],
  'answer': 'D',
  'explanation': 'The onboard AC charger converts incoming AC to DC. DC fast charging supplies DC '
                 'through the separate charging path without that conversion. The traction '
                 'inverter, low-voltage converter, and isolation monitor perform other functions.'},
 {'topic': 'EV heat pump reversing valve',
  'stem': 'An EV has a reversible heat-pump system that cools and heats the cabin without a '
          'separate resistance heater. Which component changes the refrigerant flow path between '
          'heating and cooling modes?',
  'options': ['Reversing valve',
              'Cabin temperature sensor',
              'Compressor speed sensor',
              'Refrigerant pressure transducer'],
  'answer': 'A',
  'explanation': 'The reversing valve changes refrigerant routing so the heat exchangers exchange '
                 'roles. The other devices provide measurements rather than redirecting '
                 'refrigerant flow.'},
 {'topic': 'Passive cell balancing',
  'stem': 'A battery management system uses passive balancing resistors. Near the end of charging, '
          'one series cell reaches a higher state of charge than its neighbors. What does '
          "activating that cell's balancing resistor accomplish?",
  'options': ['Transfers charge directly into the lowest cell',
              "Raises that cell's charging current",
              'Diverts some current through a bypass path',
              'Increases total pack capacity immediately'],
  'answer': 'C',
  'explanation': 'A passive balancing resistor shunts current around the selected cell and '
                 'dissipates energy as heat, allowing lower cells to catch up. It does not '
                 'directly transfer energy to another cell, increase selected-cell charging '
                 'current, or instantly increase capacity.'},
 {'topic': 'Battery energy calculation',
  'stem': 'A hypothetical EV battery supplies a constant 400 V and 25 A during a 30-minute test. '
          'Ignoring losses and voltage variation, how much electrical energy is delivered?',
  'options': ['0.5 kWh', '10 kWh', '20 kWh', '5 kWh'],
  'answer': 'D',
  'explanation': 'Power is 400 × 25 = 10,000 W or 10 kW. Over 0.5 hour, energy is 5 kWh. 10 kWh '
                 'would require an hour at this power, 20 kWh two hours, and 0.5 kWh only three '
                 'minutes.'},
 {'topic': 'Motor rotor position feedback',
  'stem': 'An EV uses a permanent-magnet synchronous traction motor with a resolver. Technician A '
          'says resolver feedback helps the inverter synchronize stator current with rotor '
          'position. Technician B says the resolver measures traction battery state of charge. Who '
          'is correct?',
  'options': ['A only', 'B only', 'Both A and B', 'Neither A nor B'],
  'answer': 'A',
  'explanation': 'Rotor angle feedback permits appropriate timing of stator currents relative to '
                 'the permanent-magnet rotor. The resolver does not measure battery state of '
                 'charge; therefore B and both are incorrect, as is neither.'},
 {'topic': 'Traction motor torque power relationship',
  'stem': 'An EV traction motor produces 100 N·m at 3,000 rpm. At 6,000 rpm, it produces 50 N·m. '
          'Ignoring losses, how does the mechanical power at the second operating point compare '
          'with the first?',
  'options': ['Half as much', 'Approximately equal', 'Twice as much', 'Four times as much'],
  'answer': 'B',
  'explanation': 'Mechanical power is torque multiplied by angular speed. Halving torque while '
                 'doubling speed leaves their product unchanged. The other ratios do not follow '
                 'from the stated measurements.'},
 {'topic': 'Contactor auxiliary feedback',
  'stem': 'An EV contactor has a mechanically linked auxiliary switch that reports its contact '
          'position. A scan tool shows an OPEN command but the verified feedback remains CLOSED. '
          'What does this discrepancy support?',
  'options': ['The precharge resistor may be open',
              'The battery current sensor may be biased',
              'The contactor coil may have an open circuit',
              'The contactor mechanism may be stuck closed'],
  'answer': 'D',
  'explanation': 'With verified mechanically linked position feedback, a closed indication despite '
                 'an open command supports a contactor that failed to open or its control failing '
                 'to release it. It does not establish a precharge resistor, current sensor, or '
                 'open coil fault.'},
 {'topic': 'Hybrid power-split operation',
  'stem': 'A power-split hybrid uses a planetary gearset linking the engine, generator and drive '
          'output. Why can engine speed vary while vehicle speed remains constant?',
  'options': ['The generator can change speed through the gearset',
              'The final-drive ratio changes continuously by itself',
              'The drive wheels disconnect from the axle shafts',
              "The battery voltage directly changes the engine's gear ratio"],
  'answer': 'A',
  'explanation': 'The linked planetary members have related speeds; controlling generator speed '
                 'permits engine speed to vary at a fixed output speed. The fixed final drive, '
                 'axle shafts, and battery voltage do not directly change the planetary tooth '
                 'ratios.'},
 {'topic': 'Charge connector temperature derating',
  'stem': 'During DC fast charging, a verified connector temperature sensor rises above its '
          'specified threshold. The battery temperature is normal and the station is otherwise '
          'operating correctly. Why would the vehicle request less charging current?',
  'options': ["To increase the connector's terminal voltage",
              "To reduce the station's output voltage to zero",
              'To reduce resistive heating at the connector',
              'To balance individual cells at the same rate'],
  'answer': 'C',
  'explanation': 'Resistive heating at the connector is proportional to current squared times '
                 'resistance. Current reduction reduces heating without necessarily changing pack '
                 'voltage, shutting charging off completely, or equalizing cell charge.'},
 {'topic': 'Isolation monitor interpretation',
  'stem': 'An EV uses a floating traction battery circuit. Its isolation monitor reports '
          'resistance from the high-voltage circuit to chassis below specification. What does this '
          'result indicate?',
  'options': ['An unintended short between both HV rails',
              'An unintended conductive path may exist to chassis',
              'Excessive series resistance in a traction cable',
              'A mismatch between commanded and actual pack current'],
  'answer': 'B',
  'explanation': 'Reduced isolation resistance suggests an unwanted conductive path to chassis. It '
                 'does not establish an HV rail-to-rail short, cable series resistance, or current '
                 'control discrepancy.'}]
RESERVE["L3"].extend(L3_ADDITIONAL_RESERVE)

# Additional original reserve questions covering distinct diagnostic skills.
ADDITIONAL_RESERVES = {'A6': [{'topic': 'Hall sensor signal duty cycle',
         'stem': 'A powered Hall position sensor uses an open-drain output with a verified pull-up '
                 'to 5 V. Its signal reaches 0 V and 5 V at the specified frequency, but the low '
                 'pulse is twice the specified duration. What parameter is abnormal?',
         'options': ['Signal amplitude',
                     'Pull-up supply voltage',
                     'Low-state duty cycle',
                     'Repetition frequency'],
         'answer': 'C',
         'explanation': 'Pulse duration relative to the period is duty cycle. With frequency and '
                        'amplitude normal, the measured change is the low-state duty cycle, not '
                        'supply or frequency.'},
        {'topic': 'Voltage divider sensor resistance',
         'stem': 'A 5 V reference feeds a 2 kΩ pull-up inside a controller. A temperature sensor '
                 'connects the signal node to ground. With the connector unplugged, voltage is 5 '
                 'V; connected, it is 1 V. What is the sensor resistance, assuming ideal wiring?',
         'options': ['500 Ω', '2 kΩ', '8 kΩ', '1 kΩ'],
         'answer': 'A',
         'explanation': 'The pull-up drops 4 V, so current is 2 mA. The sensor drops 1 V at that '
                        'current, giving 500 Ω. The other resistances do not produce this divider '
                        'ratio.'},
        {'topic': 'DC motor current and load',
         'stem': 'A hypothetical permanent-magnet DC motor runs at fixed supply voltage. During a '
                 'controlled test its speed falls when mechanical load is increased, while '
                 'measured current rises. Which physical effect accounts for the current increase?',
         'options': ['Reduced back EMF as speed falls',
                     'An increase in supply voltage',
                     'A decrease in armature inductance to zero',
                     'Reduced mechanical torque demand'],
         'answer': 'A',
         'explanation': 'At lower speed the motor develops less opposing back EMF, increasing '
                        'armature current at fixed voltage and producing more torque. Neither '
                        'supply voltage nor inductance must change, and the load increased.'},
        {'topic': 'Alternator AC ripple',
         'stem': 'A conventional alternator supplies the specified average charging voltage. A '
                 'verified oscilloscope trace at the alternator output has a repeating missing '
                 'pulse and AC ripple above specification. Which subsystem is most directly '
                 'implicated?',
         'options': ['Voltage sensing at the starter',
                     'Alternator rectifier or stator phase circuit',
                     'Battery temperature sensor',
                     'Ignition switch accessory contact'],
         'answer': 'B',
         'explanation': 'A missing repeating output pulse can indicate a rectifier diode or stator '
                        'phase problem; excessive ripple warrants checking that subsystem. Average '
                        'output voltage alone does not establish rectifier health. The other '
                        'choices do not explain the waveform.'},
        {'topic': 'Shared reference recovery',
         'stem': 'Three sensors share a regulated 5 V reference. The rail reads 0.6 V. Unplugging '
                 'sensor B restores 5 V to the other sensors; plugging B back in repeats the '
                 'failure. What is supported by these observations?',
         'options': ['All three sensors lost their grounds',
                     "The controller's reference output is permanently open",
                     'Sensor A has an open signal wire',
                     'Sensor B or its connected load is pulling the reference low'],
         'answer': 'D',
         'explanation': 'Disconnecting B removes the load that pulls down the shared rail. The '
                        'observation localizes the problem to B or something disconnected with it, '
                        'not all grounds or an open reference output.'},
        {'topic': 'Inductive flyback suppression',
         'stem': 'A low-side driver controls a relay coil with a specified flyback diode. The '
                 'circuit operates normally when energized but shows an excessive positive '
                 'control-terminal voltage spike when switched off. Which fault best explains the '
                 'spike?',
         'options': ['A shorted coil suppression diode',
                     'An open flyback diode',
                     'A stuck-closed relay contact',
                     'A higher-than-normal battery open-circuit voltage'],
         'answer': 'B',
         'explanation': 'An open diode removes the intended path for inductive current when the '
                        'driver turns off. A shorted diode would disrupt energizing; contacts and '
                        'resting battery voltage do not explain loss of suppression.'}],
 'A8': [{'topic': 'Coolant temperature cold soak',
         'stem': 'After an overnight soak, the verified ambient and intake-air temperature PIDs '
                 'are 12°C. Before starting, the coolant temperature PID reports 87°C. No block '
                 'heater is installed. Which next test is most useful?',
         'options': ['Compare ECT sensor circuit values with the specified temperature chart',
                     'Check the thermostat opening temperature while driving',
                     'Measure fuel pump pressure under load',
                     'Check the ignition timing at operating temperature'],
         'answer': 'A',
         'explanation': 'An unheated cold-soaked coolant sensor should approximate ambient '
                        'temperature. Compare its electrical circuit and sensor response with '
                        'specification; a driving thermostat test does not resolve the initial '
                        'incorrect reading.'},
        {'topic': 'Ignition spark duration',
         'stem': 'On a hypothetical secondary ignition waveform, firing voltage is normal but '
                 'spark duration is substantially shorter than the specified range on one '
                 'cylinder. Which conclusion is justified by that waveform alone?',
         'options': ['Coil primary supply is certainly open',
                     'The cylinder has a confirmed intake valve leak',
                     'The spark is sustained for less time than intended',
                     'The injector is certainly restricted'],
         'answer': 'C',
         'explanation': 'The trace establishes shortened spark duration. Many ignition or mixture '
                        'conditions can cause it; the waveform alone does not prove a supply, '
                        'valve, or injector fault.'},
        {'topic': 'Purge valve sealing',
         'stem': 'A normally closed purge valve is isolated under the OEM test procedure. With no '
                 'electrical command, applied vacuum passes through the valve. What fault is '
                 'supported?',
         'options': ['Insufficient fuel pump pressure',
                     'A purge valve that fails to seal',
                     'A vent valve stuck closed',
                     'Excessive canister capacity'],
         'answer': 'B',
         'explanation': 'Under the stated isolated, uncommanded test the normally closed valve '
                        'should seal. Vacuum passing through it supports leakage; the other '
                        'components are outside the isolated test.'},
        {'topic': 'MAP rationality key on',
         'stem': 'With ignition on and engine off, a verified local barometer reads 96 kPa '
                 'absolute. The MAP PID reads 72 kPa on an engine whose manifold is open to '
                 'atmosphere. Which reading is inconsistent with the stated conditions?',
         'options': ['The barometer reading',
                     'The MAP reading',
                     'The intake air temperature reading',
                     'The crankshaft speed reading'],
         'answer': 'B',
         'explanation': 'With the engine off and manifold equalized to ambient pressure, MAP '
                        'should agree with atmospheric pressure within tolerance. The temperature '
                        'and speed are not stated to be abnormal.'},
        {'topic': 'Oxygen sensor heater diagnosis',
         'stem': 'A hypothetical heated oxygen sensor has a separate heater circuit with specified '
                 '8 Ω resistance cold. The sensor is unplugged and its heater pins measure open '
                 'circuit. Which conclusion follows?',
         'options': ['The sensor signal circuit is shorted',
                     'The heater power supply is missing',
                     'The heater element or its internal connection is open',
                     'The sensor must be reporting a rich mixture'],
         'answer': 'C',
         'explanation': 'The measurement is across the isolated heater pins, so an open path is '
                        'inside the sensor assembly or its integral connection. It does not '
                        'establish external power or mixture status.'},
        {'topic': 'Fuel pressure regulator reference',
         'stem': 'A specified manifold-referenced fuel pressure regulator maintains a constant '
                 'pressure differential across the injectors. Rail pressure rises when manifold '
                 'vacuum is removed during a prescribed test. What does the observed rise '
                 'demonstrate?',
         'options': ['Injector flow is calibrated correctly',
                     'Fuel pump maximum volume is adequate',
                     'The regulator diaphragm has a verified leak',
                     'The regulator responds to its pressure reference'],
         'answer': 'D',
         'explanation': 'The regulator increases rail pressure as manifold absolute pressure rises '
                        'to maintain injector differential pressure. That response alone does not '
                        'prove injector flow, maximum pump capacity, or a leak.'}],
 'L1': [{'topic': 'Wideband lambda interpretation',
         'stem': 'An engine with a calibrated wideband sensor is operating in a defined open-loop '
                 'rich-power mode. The requested lambda is 0.85 and measured lambda is 0.85. Which '
                 'conclusion is supported?',
         'options': ['The sensor should instead indicate lambda 1.00',
                     'The catalyst has failed its efficiency monitor',
                     'The measured mixture matches the commanded rich mixture',
                     'The engine has a confirmed injector leak'],
         'answer': 'C',
         'explanation': 'Lambda below one represents a richer-than-stoichiometric mixture, and the '
                        'measured value matches the target. This does not establish catalyst '
                        'efficiency or a leaking injector.'},
        {'topic': 'Crankcase pressure direction',
         'stem': "A gasoline engine's specified crankcase ventilation system maintains slight "
                 'vacuum at hot idle. A verified manometer instead reads positive crankcase '
                 'pressure. Which test would best distinguish inadequate ventilation from '
                 'excessive blow-by?',
         'options': ['Measure oxygen sensor heater current',
                     'Measure charging voltage during cranking',
                     'Measure injector resistance cold',
                     'Verify ventilation flow according to the service procedure and assess '
                     'cylinder leakage'],
         'answer': 'D',
         'explanation': 'Positive crankcase pressure can result from insufficient evacuation or '
                        'excessive gas entering the crankcase. Ventilation flow and cylinder '
                        'leakage discriminate these possibilities; the other checks do not.'},
        {'topic': 'Cam phase command tracking',
         'stem': 'A variable cam timing system specifies actual angle should follow a commanded '
                 '20-degree change within two seconds. During a valid active test, actual angle '
                 'does not move. Which statement is supported?',
         'options': ['The timing chain is conclusively stretched',
                     'The camshaft sensor is conclusively shorted',
                     'The system is not achieving the commanded cam phase',
                     'The oil control valve must be electrically open'],
         'answer': 'C',
         'explanation': 'The mismatch verifies a control-performance problem, not its cause. '
                        'Mechanical timing, oil supply, actuator control and feedback remain '
                        'possible; the evidence cannot identify a specific failed part.'},
        {'topic': 'Crankshaft speed contribution',
         'stem': 'During a specified cylinder contribution test, disabling each healthy cylinder '
                 'causes a 110 rpm drop. Disabling cylinder 4 causes only a 15 rpm drop. What is '
                 'the justified conclusion?',
         'options': ['Cylinder 4 has a confirmed burned valve',
                     'Cylinder 4 has a confirmed open injector',
                     'Cylinder 4 has a confirmed failed ignition coil',
                     'Cylinder 4 contributes less torque under these test conditions'],
         'answer': 'D',
         'explanation': 'The smaller speed change indicates that cylinder 4 was contributing less '
                        'torque. It does not identify whether the cause is mechanical, fuel or '
                        'ignition.'},
        {'topic': 'Exhaust restriction pressure gradient',
         'stem': 'Under a specified loaded test, exhaust pressure measured immediately before a '
                 'converter is 9 psi and immediately after it is 1 psi. The allowed pressure drop '
                 'across it is 2 psi. What does this indicate?',
         'options': ['Excessive restriction across the converter',
                     'Excessive restriction downstream of both measurement points',
                     'Normal converter flow',
                     'A confirmed exhaust oxygen sensor fault'],
         'answer': 'A',
         'explanation': 'The measured drop is 8 psi across that component, above the stated '
                        'maximum. A downstream restriction would not alone explain the large '
                        'differential at these points; oxygen sensor operation is not '
                        'established.'},
        {'topic': 'Misfire counter operating window',
         'stem': 'A hypothetical misfire monitor uses crankshaft speed variation and is disabled '
                 'during deceleration fuel cut. Misfire counts remain zero during fuel cut '
                 'although a cylinder has an ignition fault. Why is zero count not proof of '
                 'repair?',
         'options': ['The monitor measures only fuel pressure',
                     'The monitor is not evaluating misfires in that operating state',
                     'A zero count verifies ignition under load',
                     'The counter resets mechanically when the pedal is released'],
         'answer': 'B',
         'explanation': 'A disabled monitor cannot detect the fault during the stated condition. '
                        'Test within its enabling conditions; zero counts outside them are not '
                        'evidence of good ignition.'}],
 'L4': [{'topic': 'Ultrasonic sensor mechanical coupling',
         'stem': 'A parking sensor reports a persistent close object after bumper assembly. The '
                 'specified acoustic isolator ring between sensor and cover is missing. Which '
                 'action should precede module replacement?',
         'options': ['Increase the speaker warning volume',
                     'Move the rear radar bracket',
                     'Change vehicle ride height',
                     'Restore the specified sensor isolator and retest'],
         'answer': 'D',
         'explanation': 'The specified ring limits mechanical coupling to the cover. Restoring the '
                        'correct mount and retesting addresses the identified assembly defect; the '
                        'other changes do not.'},
        {'topic': 'Steering angle plausibility',
         'stem': 'A hypothetical lane-centering system requires a learned steering angle of 0 ±2° '
                 'with the front wheels mechanically straight. The alignment is verified and the '
                 'wheels are straight, but the scan tool reads +18°. What should be investigated?',
         'options': ['Radar fascia coating',
                     'Camera windshield transmission',
                     'Steering angle signal plausibility and the specified zero-point procedure',
                     'Ultrasonic sensor frequency'],
         'answer': 'C',
         'explanation': 'The reported angle violates the stated prerequisite despite correct '
                        'mechanical centering. Verify the steering angle input and specified '
                        'learning procedure; the other checks do not explain this data mismatch.'},
        {'topic': 'Radar fascia material attenuation',
         'stem': 'After bumper refinishing, one rear radar has reduced target detection. Its '
                 'mounting position, power, communication and self-test meet specifications. The '
                 'manufacturer limits coating thickness over that radar. What should be checked '
                 'before repeating alignment?',
         'options': ['Wheel bearing preload',
                     'The refinish thickness in the radar transmission zone',
                     'Steering angle zero point',
                     "The vehicle's battery capacity"],
         'answer': 'B',
         'explanation': 'Coating thickness in the signal path can attenuate radar transmission. '
                        'Verify the specific material limit before blaming aim or electronics. The '
                        'other checks do not evaluate this change.'},
        {'topic': 'Driver monitoring camera occlusion',
         'stem': "A driver-monitoring system uses an infrared camera and reports that the driver's "
                 'eyes are not visible. The image is blocked by an accessory attached over the '
                 'camera, and communication is normal. What should be addressed before '
                 'recalibration?',
         'options': ['Battery state of charge',
                     'Rear axle alignment',
                     'Remove the obstruction and verify camera visibility',
                     'Adjust front radar target distance'],
         'answer': 'C',
         'explanation': 'An obstruction prevents the camera from observing the required feature. '
                        'Remove it and verify visibility before recalibration. The other checks do '
                        "not restore the camera's direct view."},
        {'topic': 'Surround view camera stitching',
         'stem': 'A hypothetical 360-degree camera system shows all four individual camera images '
                 'clearly. In the composite, lines crossing from one image into the next are '
                 'misaligned after mirror replacement. Which procedure directly addresses the '
                 'composite geometry?',
         'options': ['Radar yaw correction',
                     'Surround-view image alignment using the specified calibration mats',
                     'Ultrasonic tone calibration',
                     'Steering assist torque sensor zeroing'],
         'answer': 'B',
         'explanation': 'Surround-view alignment relates each camera image to a common coordinate '
                        'frame. The specified mats provide references for stitching; radar, '
                        'acoustic and steering torque procedures do not.'},
        {'topic': 'Radar target reflector specification',
         'stem': 'A static radar calibration procedure specifies a particular corner reflector '
                 'with a defined effective reflective area. A flat board of the same outer '
                 'dimensions is substituted. Why may the calibration fail?',
         'options': ['The flat board does not necessarily return radar energy as specified',
                     "The flat board changes the vehicle's wheelbase",
                     'The reflector changes vehicle heading feedback',
                     'The board prevents the scan tool from reading DTCs'],
         'answer': 'A',
         'explanation': 'A corner reflector returns radar energy toward its source over the '
                        'intended geometry. Equal physical dimensions do not make a flat board '
                        'equivalent. The other effects do not follow from the substitution.'},
        {'topic': 'Night vision thermal contrast',
         'stem': 'A hypothetical infrared night-vision camera detects pedestrians using emitted '
                 'thermal radiation. The image shows a person against a background at nearly the '
                 'same apparent temperature. What can reduce detection confidence despite a '
                 'functional camera?',
         'options': ['Low thermal contrast',
                     'Excessive vehicle thrust angle',
                     'A higher radar carrier frequency',
                     'The ultrasonic sensor pulse duration'],
         'answer': 'A',
         'explanation': 'Thermal imagery depends on differences in radiance. Similar apparent '
                        'temperatures reduce contrast and therefore distinguishability; the other '
                        'listed measures do not create thermal contrast.'},
        {'topic': 'Dynamic lane marking acquisition',
         'stem': 'A camera dynamic calibration reports that lane markings cannot be recognized. '
                 'The hypothetical procedure requires dry roads with clear markings, but the '
                 'current road markings are heavily worn. What should the technician do?',
         'options': ['Install a new camera immediately',
                     'Change static target height',
                     'Verify calibration on a route meeting the stated visibility requirements',
                     'Reset the wheel speed sensor learned values'],
         'answer': 'C',
         'explanation': 'The procedure requires visible markings. Choose a compliant route and '
                        'retry before diagnosing hardware; static target height and wheel speed '
                        'reset do not address the environmental prerequisite.'},
        {'topic': 'Lane departure enable logic',
         'stem': 'A hypothetical lane-departure warning is designed to suppress alerts on the side '
                 'where a turn signal is active. During a controlled test, the warning works with '
                 'the signal off but not with the signal on. What does this indicate?',
         'options': ['A confirmed failed warning buzzer',
                     'Normal operation under the stated suppression logic',
                     'A confirmed steering torque sensor fault',
                     'A confirmed radar aiming fault'],
         'answer': 'B',
         'explanation': 'The observed behavior matches the specified logic, which avoids warning '
                        'during an indicated lane change. The working warning with the signal off '
                        'contradicts a failed buzzer; the other faults are not demonstrated.'},
        {'topic': 'ADAS network data validity',
         'stem': 'A hypothetical collision-avoidance controller receives wheel speed over the '
                 'vehicle network. The ABS reports invalid speed data, and the collision-avoidance '
                 'controller reports an invalid-data DTC from ABS rather than loss of '
                 'communication. Which system should be investigated first?',
         'options': ['Front camera calibration',
                     'Radar aiming bracket',
                     'Headlamp range control',
                     'The ABS speed-data source'],
         'answer': 'D',
         'explanation': 'The message is reaching the receiving controller but is flagged invalid. '
                        'Investigate the source of the speed data rather than aiming sensors or '
                        'assuming a network open.'}]}
for _category, _items in ADDITIONAL_RESERVES.items():
    RESERVE[_category].extend(_items)


def eligible_reserve_counts(history):
    """Count currently eligible fallbacks using the same deterministic novelty guard."""
    return {category[0]: sum(not novelty_conflict(item, history)
                             for item in RESERVE.get(category[0], []))
            for category in CATEGORIES}


def reserve_question(category, history):
    for item in RESERVE.get(category[0], []):
        if not novelty_conflict(item, history):
            q = validate(dict(item, options=list(item["options"])))
            print("Using unused reserve question for", category[0])
            return q
    raise ValueError("No unused reserve question with a distinct concept for " + category[0])

def daily_question(category, history):
    try:
        return generate(category, history), "Independent AI review"
    except (ValueError, requests.exceptions.RequestException) as exc:
        print("Live generation unavailable:", type(exc).__name__)
        return reserve_question(category, history), "Original reserve question"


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
        "footer":{"text":"Original ASE-style practice · "+record.get("review_method","Independent AI review")+" · Not official ASE material"}}],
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
                counts = eligible_reserve_counts(history)
                print("Eligible reserve counts:", json.dumps(counts, sort_keys=True))
                for code, count in counts.items():
                    if count <= 1:
                        print(f"Reserve capacity warning: {code} has {count} eligible items")
                category=CATEGORIES[len(history)%len(CATEGORIES)]
                q,review_method=daily_question(category,history)
                record={"date":today,"number":len(history)+1,"category":category,"question":q,"split_poll":True,"review_method":review_method}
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
                                 ("Review method",record.get("review_method","Independent AI review")),("Discord message ID",record.get(a.mode+"_id","—"))])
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
