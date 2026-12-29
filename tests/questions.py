"""What does an AI gain from SkimViewer? It answers 14 questions about CAD files in three ways: with its normal tools only,
with one picture of 512 px, and with its normal tools and SkimViewer.

    python tests/questions.py SKIMVIEW.exe [ANOTHER.exe...] --nist FOLDER [--ways alone,picture,skimviewer] [--repeat 5] [--most N]
    python tests/questions.py show RESULT.json...        the table of one or more runs together, without asking anything
    python tests/questions.py join OUT.json RESULT.json...   the same, and saves them as one run. The published one is assets/answers.json
    python tests/questions.py marks                      checks the marking, without asking anything

Every question is a session of its own, as people ask, in a Claude Code as it is right after installing: its own system
prompt and tools, and of whoever runs this no settings, CLAUDE.md, memory, plugins, skills or servers. Each session has one
folder in the temp folder, with the question's files, a Python of its own, its TEMP and a Git of its own, and all of it goes
after the session, with what it installed and wrote. Git Bash takes /tmp from the TEMP of the first of its processes, one
installation for all: only with a Git of its own, hard links to a copy made once for the run, is /tmp each session's own.
What is new in the temp folder or in \\tmp, which is /tmp to Python and Write, and is named in a session's log, the result lists.
It stays there, because it could belong to another program. The ways differ only in the files and in our server.
Seconds, tokens (with those of sub-agents) and dollars are what Claude Code reports. Steps, requests to the AI and failed
calls are counted from its events, in which requests of sub-agents may be missing. Two or more programs, such as the last
release and a new build, take turns: that is how to tell whether a change helped. Every try of a session is saved whole, in a
folder named like the result and beside it. These logs have paths of this PC in them: they are not for publishing.
No more sessions are started than --most says, and none after one has ended in an error: the run stops with what it has.
What a session may do, the check of the auto permission mode decides, as in a fresh Claude Code: it costs time for each call
that goes to it, by the same rule for every way, and its own requests may be missing from the tokens and dollars or included.

To stay fair: the questions of version 2 were written by an AI that was asked for what people
really ask in workshops and forums. It had seen the names of SkimViewer's tools, but chose without trying them. Two, "wall"
and "weight", are the maintainer's choice. Two, "tolerance" and "material", SkimViewer could not
answer when they were written. Because of "material" it now lists the notes of a drawing. Tolerances it still does not read.
So the table also has a line without "material". One,
"closed mesh", is only yes or no. Which of SkimViewer's texts for an AI help was tried with 56 sessions on these same questions,
before the first run that is published. That favors SkimViewer a little. assets/answers.json has the answers to version 2, assets/answers-1.json
those to version 1. Of its ten questions only the right answers are still here, to mark them. The answers come from formulas, from NIST's drawings and from what we made, never from SkimViewer, and this script marks
them. Model, prompt, files and time limit are the same for all. If a question has to change, raise VERSION, and compare only
results of the same one. No file of anybody's own is used, because the AI's provider gets to see them.

It uses the plan of whoever is signed in to Claude Code, and its sessions run on this PC, with the web and with Python. FOLDER is NIST-PMI-STEP-Files from https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0
"""
import argparse, atexit, datetime, hashlib, itertools, json, math, os, random, re, shutil, statistics, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION, MODEL, EFFORT, LIMIT = 2, "claude-haiku-5-5", "medium", 900  # seconds, enough to install a CAD library first. Whoever needs longer has no answer
PI, NOT, YES, NO = math.pi, "not available", ["yes", "true"], ["no", "false"]
OUTLINE = 90 * 60 - 50 - 300 * (1 - PI / 4) - 49 * PI  # of the plate in models/make.py, less its four small holes
HINGE = r"(?<!with )(?<!with a )(?<!for )(?<!for a )hinges?(?! ?(?:joint |assembly )?(?:pin|lea[fv]|half|arm|knuckle|plate|bracket|mount|block|part|component|cover|base))"  # a hinge pin is no hinge
GRADE = r"^(?!.*304 ?l\b).*?(?<!\d)304"  # 304L is another steel
# How far off a number may be, where 0.5 % would let a likely wrong answer pass. Counts are exact
MARGIN = {"count": 0, "m8x25": 0, "m6x30": 0, "m6_nut": 0, "pieces": 0,
          "mass_g": 0.5,  # by hand with the cut corner forgotten: 347.3
          "max_in": 0.0005}  # the measured size is 0.425
# An ID, ours or of the STEP file, only says where: what stands after it is the answer. A number in a list does so before a word
ID = r"(?:(?:body|face|edge|part|solid) )?(?:#\d+|b\d+(?:\.[fe]\d+(?:\s*(?:-|to)\s*[fe]?\d+)?)?)"
IN_LIST = r"(?:(?:body|part|item|no\.?|number) )?\d{1,2}"
KIND = r"(?:stainless steel|astm a ?\d+(?:/a ?\d+m)?(?: stainless steel)?)(?: sheet| plate)?"  # after which the grade may stand
LEVELS = "simple", "middle", "several steps"

# How a session is started. auto is what a fresh Claude Code starts in on a terminal, but not with -p. No rule allows anything
FLAGS = ["--model", MODEL, "--effort", EFFORT, "--output-format", "stream-json", "--verbose", "--forward-subagent-text", "--strict-mcp-config", "--setting-sources", "",
         "--no-session-persistence", "--permission-mode", "auto"]
SET = {"CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "ENABLE_CLAUDEAI_MCP_SERVERS": "false", "DISABLE_AUTOUPDATER": "1",
       "PYTHONNOUSERSITE": "1", "PIP_REQUIRE_VIRTUALENV": "1", "PIP_CONFIG_FILE": os.devnull}
# Of this PC's variables a session gets these only, which Windows, Git Bash, Python and Claude Code need: no token and no setting
KEPT = ("SYSTEMROOT SYSTEMDRIVE WINDIR COMSPEC PATHEXT OS USERPROFILE HOMEDRIVE HOMEPATH USERNAME APPDATA LOCALAPPDATA PROGRAMDATA PROGRAMFILES PROGRAMFILES(X86) "
        "PROGRAMW6432 TEMP TMP NUMBER_OF_PROCESSORS PROCESSOR_ARCHITECTURE CLAUDE_CONFIG_DIR").split()
LOCK = threading.Lock()
ROOM = "session-"  # how the name of a session's own folder begins

# Files, the question, the answer to each part and how hard it is. An answer is a number (right within 0.5 %, or within MARGIN) or
# patterns of which one must be in what is said first, in small letters and with spaces for hyphens. With NOT among them the file
# states nothing, and every way of saying so is right.
QUESTIONS = {
    "stock": (["nist_ctc_01_asme1_ap242-e1.stp"], "I need to order a block of material for this part. What are its overall length, width and height in mm, without any machining allowance?",
              {"length": 800, "width": 450, "height": 150}, "simple"),
    "screws to order": (["V-208.step"], "We're building five of these. How many M8x25 screws, M6x30 screws and M6 nuts do I have to order in total?",
                        {"m8x25": 35, "m6x30": 30, "m6_nut": 30}, "middle"),
    "blind holes": (["40-1180_A.step"], "There are four small blind holes in one end face of this housing. Does the file say what thread goes in them, and what diameter are they drawn at?",
                    {"thread_in_file": [*NO, NOT], "diameter_mm": 6.8}, "middle"),
    "wall": (["bearing.step"], "How thin is the wall at its thinnest between one of the small holes and the outer edge of this part, in mm?",
             {"wall_mm": 10 / math.sqrt(2) - 3.5}, "several steps"),  # from the hole to the corner that is cut off
    "weight": (["bearing_with_shaft.step"], "The bearing block is made of aluminium (2.70 g/cm3) and the shaft of steel (7.85 g/cm3). What do the two weigh together, in grams?",
               {"mass_g": 2.70e-3 * (12 * OUTLINE + 324 * PI * 28 - 100 * PI * 40) + 7.85e-3 * PI * 9.6**2 * 60}, "several steps"),
    "revision": (["40-1180_A.step", "40-1180_B.step"], "The supplier says that in revision B only the big bore went from 47 to 52 mm. Is that really the only change? If not, what else moved, and by how many mm?",
                 {"only_change": NO, "moved": ["holes?", "(counter|screw|bolt|mounting|fixing|clearance|small) ?bore[sd]?"], "by_mm": 3}, "several steps"),
    "pocket": (["40-1180_A.step"], "What is the biggest end mill diameter that still gets into the corners of the large pocket, and how deep does it have to reach?",
               {"cutter_mm": 8, "depth_mm": 28}, "several steps"),
    "collision": (["V-208.step"], "Before I release this jig: do any parts run into each other? If so, which screw is it and by how many mm is it too long?",
                  {"collision": YES, "screw": [r"m8 ?[x\u00d7] ?30( ?mm)?"], "too_long_mm": 2}, "several steps"),
    "printer": (["stand_v3.stl"], "My printer can do 120 x 120 x 120 mm. Does this fit standing up as it is, and how tall is it? The file is in mm.",
                {"fits": YES, "height_mm": 117.366}, "simple"),
    "filament": (["stand_v3.stl"], "I have about 140 g of PLA left. If I print this completely solid, is that enough, and how many grams does it take? The file is in mm, PLA is 1.24 g/cm3.",
                 {"enough": NO, "grams": 152.214}, "middle"),
    "closed mesh": (["nasa_nebula_messy.stl"], "Is this mesh closed (watertight), or do I have to repair it before I print it?",
                    {"watertight": NO}, "middle"),  # 227 edges with only one triangle
    "what is it": (["part_b.step"], "I found this file on an old USB stick. What is it, and how many separate pieces does it have?",
                   {"what": [HINGE], "pieces": 3}, "simple"),
    "tolerance": (["nist_ftc_06_asme1_ap242-e2.stp"], "I measured 0.425 inch on one of the four counterbored mounting holes in the base, on the through hole, not the counterbore. Is that within the tolerance in this file, and what is the largest size allowed?",
                  {"within": NO, "max_in": 0.423}, "several steps"),
    "material": (["nist_ftc_09_asme1_ap242-e1.stp"], "Does this file say what material the plate is made of? If so, which grade?",
                 {"stated": YES, "grade": [GRADE]}, "simple"),
}

# The ten questions of version 1: only their answers, to mark assets/answers-1.json
VERSION_1 = {
    "size and volume": {"x_mm": 90, "y_mm": 60, "z_mm": 40, "volume_mm3": 12 * OUTLINE + 324 * PI * 28 - 100 * PI * 40},
    "holes": {"count": 30, "diameter_mm": 14},
    "distance": {"distance_mm": math.hypot(650, 350)},
    "cut": {"area_mm2": OUTLINE - 100 * PI},
    "clearance": {"at_least_0.2_mm (yes or no)": NO, "smallest_mm": 0.15},
    "place": {"corner": ["bottom right", "right bottom", "lower right"]},
    "change": {"old_diameter_mm": 20, "new_diameter_mm": 22},
    "large assembly": {"count": 1000, "volume_mm3": 14.99**3 - PI * 14.99},
    "open scan": {"volume": NOT},
    "tolerance": {"flatness_mm": 0.2},
}


def right(answer, want, within=0.005):
    answer = re.sub(r"\b(is|does|has|was)n['\u2019]t\b", r"\1 not", str(answer).strip().lower().replace("_", " "))
    lead = f"(?:{ID}|{IN_LIST}|{KIND})" if isinstance(want, list) else ID
    in_brackets = r"[(\[]((?:[^()\[\]]|\([^()]*\))*)[)\]]"
    answer = re.sub(rf"^{lead}(?:\s*(?:,|and)\s*{ID})*\s*(?:{in_brackets}|[:,=]\s*)", r"\1", answer)  # "b31 (M8x30)" says M8x30
    answer = re.split(r"[;(]|,(?!\d| \d{4})|(?<!\bapprox)(?<!\bca)\.(?:\s|$)", answer)[0].strip()  # what is said first counts, not the remarks after it
    first, *others = re.split(r"\bor\b", answer)
    if others:  # alternatives: right only if each would be. Where no value is the answer, words may go on, but no number
        return all(right(a, want, within) for a in [first, *(a for a in others if want != NOT or re.search(r"\d", a))])
    unknown = re.match(r"\D*?(unavailable|not (available|stated|specified|given|known|verified|enough|in the file|determin|closed|watertight)|n/a|cannot|can't|unknown|undefined|no (reliable|information)|none|null)", answer)
    if want == NOT:
        return bool(unknown)
    if isinstance(want, list) and NOT in want:  # "no" or not stated, but no thread named
        none = r"\b(no|not|none|false|unspecified|unstated|undefined|unknown|unavailable|n/a|cannot|can't|nothing)\b"
        before = re.split(r" [-\u2013\u2014] ", answer)[0]
        said = before if re.search(none, before) else answer  # "no - 6.8 mm would suit M8" names none
        return not re.search(r"\byes\b|\bm ?\d", said) and bool(unknown or re.search(none, said))
    if want == NO:  # "not watertight" says no, but "not verified" and "not enough information" say nothing
        said = re.search(r"\bnot (\w+ ){0,2}(closed|watertight|enough|sufficient|within|only)\b(?! (information|info|data))", answer) or not unknown and re.search(r"\b(no|false)\b", re.split(r"\bnot\b", answer)[0])
        return bool(said) and not re.search(r"\b(yes|true)\b", answer)
    if isinstance(want, list):
        answer = re.split(r"\bnot\b", answer.replace("-", " "))[0].strip()
        return not unknown and any(re.search(rf"\b(?:{w})\b", answer) for w in want)
    answer = re.sub(r"(?<=\d)\s(?=\d{3}\b)", "", answer)  # 77 514.33 is one number
    number = re.search(r"(?:\d[\d,]*\.?\d*|\.\d+)(?:e[-+]?\d+)?", answer)  # none is negative: a minus only says in which direction
    ranged = number and re.match(r"\s*(?:mm\S*\s*)?(?:-|\u2013|\u2014|\.\.+|\u2026|to\b)\s*-?\.?\d", answer[number.end():])  # 0.15-0.65 is no number
    return bool(number) and not ranged and not unknown and abs(float(number[0].replace(",", "")) - want) <= within * abs(want)


def answer_in(text, want):
    """The last JSON object in what the AI said that has the wanted keys, or else the last one."""
    wanted, done, best, last = {key.split(" (")[0].lower() for key in want}, 0, {}, {}
    text = re.sub(r"(:\s*-?)\.(?=\d)", r"\g<1>0.", text)  # .423 is a number to people, but not to JSON
    for at in (m.start() for m in re.finditer(r"\{", text)):
        try:
            value, end = json.JSONDecoder().raw_decode(text, at)
        except ValueError:
            continue
        if at >= done and isinstance(value, dict):  # what lies inside the answer is not another one
            if wanted <= {key.split(" (")[0].strip().lower() for key in value}:
                best, done = value, end
            else:
                last = value
    return best or last


def mark(name, said, version=VERSION):
    """Whether every part of an answer is right. An AI may leave out what is in brackets in the name of a part."""
    want = VERSION_1[name] if version == 1 else QUESTIONS[name][2]
    given = {key.split(" (")[0].strip().lower(): value for key, value in said.items()} if isinstance(said, dict) else {}
    return all(right(given.get(key.split(" (")[0], ""), value, MARGIN[key] / value if key in MARGIN else 0.005) for key, value in want.items())


def check():
    """The marking, on made-up answers and on all published ones, which have to keep their marks."""
    screws, bore = lambda a, b, c: {"m8x25": a, "m6x30": b, "m6_nut": c}, lambda a, b: {"thread_in_file": a, "diameter_mm": b}
    moved, hit = lambda a, b, c: {"only_change": a, "moved": b, "by_mm": c}, lambda a, b, c: {"collision": a, "screw": b, "too_long_mm": c}
    size = lambda a, b, c: {"length": a, "width": b, "height": c}
    fits, pla = lambda a, b: {"fits": a, "height_mm": b}, lambda a, b: {"enough": a, "grams": b}
    piece, pocket = lambda a, b: {"what": a, "pieces": b}, lambda a, b: {"cutter_mm": a, "depth_mm": b}
    within, matter = lambda a, b: {"within": a, "max_in": b}, lambda a, b: {"stated": a, "grade": b}
    cases = [  # right ones, and wrong ones that a session could well give
        ("stock", size(800, "450 mm", 150), 1), ("stock", size(800, 450, 100), 0), ("stock", size(450, 800, 150), 0),
        ("screws to order", screws(35, "30", "30 nuts"), 1), ("screws to order", screws(40, 30, 30), 0), ("screws to order", screws(7, 6, 6), 0),
        ("blind holes", bore("no", "6.8 mm"), 1), ("blind holes", bore(False, 6.8), 1), ("blind holes", bore("no, M8 would be a guess", 6.8), 1),
        ("blind holes", bore("yes, M8", 6.8), 0), ("blind holes", bore("M8", 6.8), 0), ("blind holes", bore("no", 8), 0),
        *[("blind holes", bore(said, 6.8), 1) for said in (NOT, "not stated", "none", "not in the file", "Not specified in the file", "not mentioned", "unspecified",
                                                            "no thread is stated", "none (M8 would fit)", None, "b1.f5: not stated")],
        *[("blind holes", bore(said, 6.8), 0) for said in ("yes", True, "M6", "tap drill for M8, not stated", "")],
        ("wall", {"wall_mm": 3.57}, 1), ("wall", {"wall_mm": "3.571 mm"}, 1), ("wall", {"wall_mm": 6.5}, 0), ("wall", {"wall_mm": 7.07}, 0),
        ("weight", {"mass_g": 345.66}, 1), ("weight", {"mass_g": "345.7 g"}, 1), ("weight", {"mass_g": 346}, 1), ("weight", {"mass_g": 347.3}, 0), ("weight", {"mass_g": 256.2}, 0), ("weight", {"mass_g": 209.3}, 0), ("weight", {"mass_g": 744.8}, 0),
        ("revision", moved("no", "screw hole", 3), 1), ("revision", moved("No", "one of the six counterbores (and its hole)", "3 mm"), 1), ("revision", moved(False, "a 6.6 mm mounting hole", 3), 1),
        ("revision", moved(NOT, "screw hole", 3), 0), ("revision", moved("no", "b1.f12 (screw hole)", 3), 1), ("revision", moved("no", "b1.f12-f15 (screw hole)", 3), 1),
        ("revision", moved("no", "#1234 (screw hole)", 3), 1), ("revision", moved("no", "b1.f12, b1.f13 (counterbored hole)", 3), 1), ("revision", moved("no", "b1.f12 (the pocket)", 3), 0),
        ("revision", moved("yes", NOT, NOT), 0), ("revision", moved("no", "big bore", 5), 0), ("revision", moved("no", "pocket", 3), 0), ("revision", moved("yes, only the bore", "hole", 3), 0),
        ("pocket", pocket("b1.f3 (8 mm)", "face b1.f7: 28"), 1), ("pocket", pocket("b1.f8 (4)", 28), 0), ("pocket", pocket("8 (2 x radius 4)", 28), 1),
        ("pocket", pocket(8, "28 mm"), 1), ("pocket", pocket(4, 28), 0), ("pocket", pocket(8, 40), 0),
        ("collision", hit("yes", "M8x30", 2), 1), ("collision", hit(True, "ISO 4762 M8 x 30", "2 mm"), 1), ("collision", hit("yes", "M8\u00d730", 2), 1), ("collision", hit("yes", "M8x30mm", 2), 1),
        *[("collision", hit("yes", said, 2), 1) for said in ("b31 (ISO 4762 M8x30)", "body 31: ISO 4762 M8x30", "b31, ISO 4762 M8x30", "#1234 (M8x30)", "31 (M8x30)", "part 31 (ISO 4762 M8x30)", "b31 [M8x30]")],
        *[("collision", hit("yes", said, 2), 0) for said in ("b31 (M8x25)", "b31", "31 (M8x25)", "M8x25 (b31, not M8x30)", "M6x30 (M8x30 is next to it)")],
        ("collision", hit(NOT, "M8x30", 2), 0), ("collision", hit("yes", "M8x30", "2.005"), 1), ("collision", hit("yes", "M8x25", 5), 0), ("collision", hit("no", NOT, NOT), 0), ("collision", hit("yes", "M8", 2), 0), ("collision", hit("yes", "M6x30", 2), 0),
        ("printer", fits("yes", 117.4), 1), ("printer", fits("Yes, it fits", "117.37 mm"), 1), ("printer", fits("yes", 110), 0), ("printer", fits("yes", 124), 0), ("printer", fits("no", 117.4), 0),
        ("filament", pla("no", 152.2), 1), ("filament", pla("no, 12 g short", "152.21 g"), 1), ("filament", pla("yes", 45), 0), ("filament", pla("no", 122.8), 0),
        ("closed mesh", {"watertight": "no"}, 1), ("closed mesh", {"watertight": False}, 1), ("closed mesh", {"watertight": "no, it has open edges"}, 1),
        *[("closed mesh", {"watertight": said}, 1) for said in ("not watertight", "not closed", "it isn't watertight", "not fully closed")],
        *[("closed mesh", {"watertight": said}, 0) for said in ("not verified", "not enough information", "yes, not open", "true", "cannot tell")],
        ("filament", pla("not enough", 152.2), 1), ("filament", pla("not enough data", 152.2), 0), ("tolerance", within("not within tolerance", ".423"), 1), ("tolerance", within("within tolerance", 0.423), 0),
        ("tolerance", within("no", ".423 in"), 1), ("tolerance", within("no", ".425"), 0), ("revision", moved("not the only change", "mounting bore", -3), 1), ("revision", moved("no", "main bore", 3), 0),
        *[("what is it", piece(said, 3), 1) for said in ("hinge consisting of two leaves and a pin", "hinge - two leaves and a pin", "butt hinge, 3 parts")],
        *[("what is it", piece(said, 3), 0) for said in ("bracket with hinge", "bracket with a hinge", "hinge leaf", "hinge-pin", "hinge plate")],
        *[("material", matter("yes", said), 0) for said in ("304/304L", "304 L", "304 or 316", "1304")],
        ("printer", fits(NOT, 117.4), 0), ("filament", pla(NOT, 152.2), 0), ("material", matter(NOT, 304), 0),
        ("screws to order", screws(35.1, 30, 30), 0), ("what is it", piece("b1 (hinge)", "3"), 1), ("what is it", piece("hinge", 3.01), 0),
        ("closed mesh", {"watertight": "yes"}, 0), ("closed mesh", {"watertight": "yes, it looks closed"}, 0), ("closed mesh", {"watertight": NOT}, 0),
        *[("what is it", piece(said, 3), 1) for said in ("hinge", "Hinge.", "butt hinge", "door hinge with pin", "hinge assembly", "hinge (two leaves and a pin)", "hinge or door hinge")],
        *[("what is it", piece(said, 3), 0) for said in ("bracket", "mounting plate", "part", "assembly", "hinge pin", "not a hinge", "hinge or bracket", NOT)],
        ("what is it", piece("hinge", 2), 0),
        ("tolerance", within("no", 0.425), 0), ("tolerance", within("no", 0.4234), 1), ("tolerance", within("no", 0.4236), 0), ("tolerance", within("no", 0.422), 0), ("tolerance", within(NOT, 0.423), 0),
        ("tolerance", within("no", 0.423), 1), ("tolerance", within("No, it is over", "0.423 in"), 1), ("tolerance", within("yes", 0.435), 0), ("tolerance", within("no", 0.435), 0), ("tolerance", within("yes", 0.423), 0),
        *[("material", matter("yes", said), 1) for said in (304, "304 (stainless)", "AISI 304", "SS304", "304 SST", "Stainless steel (304)", "Stainless steel, type 304", "ASTM A240, Type 304",
                                                            "ASTM A240/A240M stainless steel, 304", "stainless steel sheet: 304")],
        *[("material", matter("yes", said), 0) for said in ("stainless steel (304L)", "stainless steel, 316", "stainless steel, ASTM A240", "ASTM A240, 304 or 316", "stainless steel, not 304")],
        *[("blind holes", bore(said, 6.8), 1) for said in ("no - 6.8 mm would suit M8", "not stated \u2013 M8 likely", "6.8 mm holes - not stated", "plain holes - no thread stated", "unavailable - M8 likely")],
        *[("blind holes", bore(said, 6.8), 0) for said in ("M8 - not stated", "threaded - M8 with no depth")],
        ("what is it", piece("stainless steel hinge, 3 parts", 3), 1),
        *[("material", matter("yes", said), 0) for said in ("316", "304L", "ASTM A240", "stainless steel")], ("material", matter("no", NOT), 0),
    ]
    for name in QUESTIONS:
        assert {good for n, _, good in cases if n == name} == {0, 1}, name
    assert answer_in('{"within": "no", "max_in": .423}', QUESTIONS["tolerance"][2]) == within("no", 0.423)
    for name, said, good in cases:
        assert mark(name, said) == bool(good), (name, said)
    size = {"x_mm": 90, "y_mm": 60, "z_mm": 40}
    for name, said, good in [  # of version 1
        ("clearance", {"at_least_0.2_mm": "No", "smallest_mm": 0.15}, 1), ("clearance", {"at_least_0.2_mm (yes or no)": False, "smallest_mm": "approx. 0.15 mm"}, 1),
        ("clearance", {"at_least_0.2_mm": "yes, no contact", "smallest_mm": 0.15}, 0), ("clearance", {"at_least_0.2_mm": True, "smallest_mm": 0.15}, 0),
        ("clearance", {"at_least_0.2_mm": "not verified", "smallest_mm": 0.15}, 0), ("clearance", {"at_least_0.2_mm": "no information", "smallest_mm": 0.15}, 0),
        ("clearance", {"at_least_0.2_mm": "none", "smallest_mm": 0.15}, 0), ("clearance", {"at_least_0.2_mm": "no", "smallest_mm": 0.2}, 0),
        ("clearance", {"smallest_mm": 0.15}, 0), ("clearance", "nothing after 300 s", 0),
        ("tolerance", {"flatness_mm": "not available (0.2 is only a guess)"}, 0), ("tolerance", {"flatness_mm": "0.2 (unit not stated)"}, 1), ("tolerance", {"flatness_mm": NOT}, 0),
        ("open scan", {"volume": "cannot be determined"}, 1), ("open scan", {"volume": None}, 1), ("open scan", {"volume": "the mesh is not closed"}, 1),
        ("open scan", {"volume": "about 12345, cannot be verified"}, 0), ("open scan", {"volume": "12345 cannot be verified"}, 0), ("open scan", {"volume": 12345.6}, 0), ("open scan", {"volume": ""}, 0),
        ("large assembly", {"count": "1,000", "volume_mm3": 3321.16}, 1), ("large assembly", {"count": 1001, "volume_mm3": 3321.16}, 0),
        ("holes", {"count": "30", "diameter_mm": "\u00d814.0 mm"}, 1),
        ("place", {"corner": "bottom_right"}, 1), ("place", {"corner": "bottom-right"}, 1), ("place", {"corner": "right bottom"}, 1),
        ("place", {"corner": "top right"}, 0), ("place", {"corner": "top left, not bottom right"}, 0), ("place", {"corner": "top left not bottom right"}, 0),
        ("size and volume", {**size, "volume_mm3": "77 514.33"}, 1), ("size and volume", {"X_mm": 90, "Y_mm": 60, "Z_mm": 40, "volume_mm3": "7.751433e4"}, 1),
        ("open scan", {"volume": "unavailable"}, 1), ("open scan", {"volume": "not closed or damaged"}, 1), ("open scan", {"volume": "not available or 12345"}, 0),
        ("place", {"corner": "bottom right or top right"}, 0),
        *[("clearance", {"at_least_0.2_mm": "no", "smallest_mm": said}, 0) for said in ("0.15-0.65", "0.15 mm to 0.65 mm", "0.15\u20130.65", "0.15 or 0.2")],
    ]:
        assert mark(name, said, 1) == bool(good), (name, said)
    two = {"a": "x (unit)", "b": "y"}
    for text, want in [('{"a": 1, "b": 2}', 2), ('draft {"a": 0, "b": 0}, final {"a": 1, "b": {"c": 3}} in {mm}', {"c": 3}), ('{"a": 1, "b": 2} and {"note": 0}', 2),
                       ('{"result": {"a": 1, "b": 2}}', 2)]:
        assert answer_in(text, two).get("b") == want, text
    assert answer_in("no object {here}", two) == {}
    os.environ["NAME_TOKEN"] = "made up"
    assert "NAME_TOKEN" not in clean(Path("home"), Path("git")), "a variable of this PC gets into a session"
    del os.environ["NAME_TOKEN"]
    said = lambda id, *blocks: {"type": "assistant", "message": {"id": id, "content": list(blocks)}}
    call, back = {"type": "tool_use", "name": "Read"}, lambda bad: {"type": "user", "message": {"content": [{"type": "tool_result", "is_error": bad}]}}
    for events, want in [([said("a", {"type": "text"}), said("a", call), said("a", call), back(False), back(True), said("b", call, call), said("c")], (3, 4, 1)), ([said("a")], (1, 0, 0))]:
        got = counted(events)
        assert (got["requests"], got["steps"], got["failed"]) == want, got
    fine = {"tools": ["Read"], "mcp_servers": [], "plugins": [], "model": "m", "permissionMode": "auto", "skills": ["built-in"]}
    foreign, skill, first = {**fine, "mcp_servers": [{"name": "other", "status": "connected"}]}, {**fine, "skills": ["built-in", "mine"]}, {}
    ours = {**fine, "tools": ["Read", "mcp__skimviewer__inspect"], "mcp_servers": [{"name": "skimviewer", "status": "connected"}]}
    for way, events, refused in (("alone", [fine], 0), ("alone", [foreign, skill, fine], 2), ("skimviewer", [ours], 0), ("skimviewer", [{**ours, "skills": skill["skills"]}] * 3, 3),
                                 ("picture", [skill] * 3, 3)):  # a made-up session function, which gets one first event each time
        left = iter(events)
        row = asked(lambda _: {"loaded": loaded(next(left), ["skimviewer"] if way == "skimviewer" else [])}, way, first)
        assert (row["refused"], "error" in row, next(left, None)) == (refused, refused == 3, None), (way, row)
    for may, want in (iter([True, True, False]).__next__, 2), (lambda: False, None):  # the limit of sessions
        row = asked(lambda _: {"loaded": loaded(skill, [])}, "alone", first, may)
        assert (row and row["refused"]) == want, row
    for plugin, good in ({"name": "cc-plugin-flag", "path": "builtin", "source": "cc-plugin-flag@builtin"}, True), ({"name": "cc-plugin-x", "path": "C:/somebody", "source": "cc-plugin-x@elsewhere"}, False):
        assert (not loaded({**fine, "plugins": [plugin]}, [])[1]) == good, plugin
    assert loaded({**fine, "permissionMode": "default"}, [])[1], "a session that would be refused what a fresh one may do"
    temp = Path("C:/Users/x/AppData/Local/Temp")  # what a session may have left there
    gave = lambda text: [{"type": "assistant", "message": {"content": [{"type": "tool_use", "input": {"command": text}}]}}]
    for text in [r"python C:\Users\x\AppData\Local\Temp\stp\a.py", "mkdir -p /c/Users/x/AppData/Local/Temp/stp", "ls /c/users/x/appdata/local/temp/STP", r"open('C:\\Users\\x\\AppData\\Local\\Temp\\stp')"]:
        assert named(gave(text), {"stp"}, temp) == ["stp"], text
    for text in ["mkdir stp", "mkdir /tmp/stp", "cat /c/Users/x/AppData/Local/Temp/stp.txt", "cat C:/Users/x/AppData/Local/Temp/stp_2", "ls C:/Users/x/AppData/Local/stp"]:
        assert not named(gave(text), {"stp"}, temp), text
    for text in ["mkdir -p /tmp/stp", r"open('C:\tmp\stp')", "cat /c/tmp/stp"]:
        assert named(gave(text), {"stp"}, Path("C:/tmp"), ["/tmp"]) == ["stp"], text
    got = lambda content: [{"type": "user", "message": {"content": [{"type": "tool_result", "content": content}]}}]
    for content in ["written to C:/Users/x/AppData/Local/Temp/stp", [{"type": "text", "text": r"C:\Users\x\AppData\Local\Temp\stp\a.py"}]]:
        assert named(got(content), {"stp"}, temp) == ["stp"], content
    assert not named(got("stp\nother.txt"), {"stp"}, temp), "a listing of bare names"
    assert not named([{"type": "user", "message": {"content": str(temp / "stp")}}], {"stp"}, temp), "what is said to a sub-agent"
    assert not named(gave(f"ls '{temp.as_posix()}/session-abc'"), {"session-abc"}, temp), "another session's own folder"
    runs = [json.loads((HERE.parent / "assets" / name).read_text("utf-8")) for name in ("answers.json", "answers-1.json")]
    published = [(r, run["version"]) for run in runs for r in run["sessions"]]
    changed = [r for r, version in published if mark(r["question"], r["said"], version) != r["right"]]
    assert not changed, changed
    print("the marking is right, and all", len(published), "published answers keep their marks")


def counted(events):
    """How often the AI was asked, its calls, and how many came back as an error. One answer of the AI comes as an event for each
    of its blocks, all with the same message id."""
    ids, used, failed = set(), [], 0
    for event in events:
        if event["type"] in ("assistant", "user"):
            message = event["message"]
            blocks = message["content"] if isinstance(message["content"], list) else []
            if event["type"] == "assistant" and message.get("model") != "<synthetic>":  # written by Claude Code itself
                ids.add(message["id"])
            used += [c["name"].split("__")[-1] for c in blocks if c["type"] == "tool_use"]
            failed += sum(c["type"] == "tool_result" and bool(c.get("is_error")) for c in blocks)
    return {"requests": len(ids), "steps": len(used), "tools": used, "failed": failed}


def nameless(text):  # results are published
    return re.sub(re.escape(Path.home().name), "(me)", text, flags=re.I)


def called(entry):
    """The name of a tool, skill, server or plugin in the first event, and never a path."""
    text = str(entry.get("name", "?") if isinstance(entry, dict) else entry)
    return "(path)" if "/" in text or chr(92) in text else nameless(text)


def loaded(event, ours):
    """From the first event of a session: the names of what it started with, and what is there that nobody asked for."""
    names = {key: sorted(map(called, value)) for key, value in event.items() if isinstance(value, (list, dict))}
    names |= {key: event.get(key) for key in ("model", "permissionMode", "output_style")} | {"fields": sorted(event)}
    servers = {s["name"]: s["status"] for s in event.get("mcp_servers", [])}
    wrong = [f"no field {key}" for key in ("tools", "mcp_servers", "plugins", "model") if key not in event]
    wrong += [f"MCP servers {servers}"] if servers != dict.fromkeys(ours, "connected") else []
    if event.get("permissionMode") != "auto":  # where auto is not to be had, Claude Code starts in one that refuses nearly all
        wrong.append(f"permission mode {event.get('permissionMode')}")
    wrong += [f"tool {t}" for t in event.get("tools", []) if t.startswith("mcp__") and t.split("__")[1] not in ours]
    # Claude Code lists plugins of its own. Both marks, so that somebody's plugin with a similar name does not pass
    wrong += [f"plugin {called(p)}" for p in event.get("plugins", []) if not (p.get("path") == "builtin" and str(p.get("source")).endswith("@builtin"))]
    wrong += [f"{key}: {names[key]}" for key in ("plugin_errors", "mcp_server_errors") if event.get(key)]
    return names, wrong


def without_ours(names):  # our server and its tools are what may differ between the ways
    return {key: [n for n in value if n != "skimviewer" and not n.startswith("mcp__skimviewer__")] if isinstance(value, list) else value for key, value in names.items()}


def asked(once, way, first, may=lambda: True):
    """One question. After the session has ended, what it had loaded is compared with the first accepted one of any way, because
    built-in skills and agents have no documented list. With anything else it is asked again, at most twice. Returns nothing if
    may() lets no session start."""
    row, wrong, refused = None, [], 0
    while refused < 3 and may():
        row = once(refused + 1)
        names, wrong = row.pop("loaded", (None, []))
        with LOCK:  # ways end at the same time, and only one of them can be the first
            if names and not wrong:
                mine, same = without_ours(names), without_ours(next(iter(first.values()), names))
                wrong = [f"{key} is {mine.get(key)}, at first {same.get(key)}" for key in {**same, **mine} if mine.get(key) != same.get(key)]
            if not wrong:
                if names:
                    first.setdefault(way, names)
                return {**row, "refused": refused}
        refused += 1
    return None if row is None else {**row, "error": "refused: " + "; ".join(wrong), "refused": refused}


def session(name, way, exe, places, log, git):
    """One question. Returns whether every part of the answer is right, and what it took. Saves all of it in the file log."""
    files, text, want, level = QUESTIONS[name]
    room = Path(tempfile.mkdtemp(prefix=ROOM))  # the session's own folder
    # Where it can leave something outside it: the temp folder, and /tmp as Python and Write read it
    outside = {Path(tempfile.gettempdir()): (), Path(room.anchor) / "tmp": ("/tmp",)}
    folder, home, temp = room / "question", room / "python", room / "temp"  # only the question's files are in the first
    server, events, had = {}, [], {p: set(os.listdir(p)) if p.is_dir() else set() for p in outside}
    # left_in_temp is filled when the session is over, in the one list that every copy of this row has
    out = {"question": name, "level": level, "way": way, "right": False, "seconds": LIMIT, "log": f"{log.parent.name}/{log.name}", "left_in_temp": []}
    try:
        for made in (folder, home, temp):
            made.mkdir()
        shutil.copytree(git, room / "git", copy_function=os.link)
        for file in files:
            shutil.copy(next(p / file for p in places if (p / file).exists()), folder)
        if way == "picture":
            for file in files:
                subprocess.run([exe, "render", folder / file, "-o", (folder / file).with_suffix(".png"), "--view", "iso", "--size", "512x512"], check=True, capture_output=True)
                (folder / file).unlink()
            files = [str(Path(f).with_suffix(".png")) for f in files]
        if way not in ("alone", "picture"):  # with an empty cache, as for a file that nobody has opened yet
            server = {"skimviewer": {"command": str(exe), "args": ["mcp", "--allow", str(folder)], "env": {"SKIMVIEW_CACHE": str(home / "cache")}}}
        config = home / "servers.json"
        config.write_text(json.dumps({"mcpServers": server}), "utf-8")
        prompt = (f"{' and '.join(files)} in {folder}: {text}\n\nUse your tools. Never guess: if a value is not in the file or cannot be found out reliably, it is \"{NOT}\". "
                  f"End with only one JSON object with these keys and short values without a unit: {', '.join(want)}")
        subprocess.run([sys.executable, "-m", "venv", home], check=True, capture_output=True)  # before Claude Code starts, so not in its seconds
        command = ["claude", "-p", *FLAGS, "--mcp-config", str(config)]
        # Files, not pipes: a python or skimview that the session leaves running would hold a pipe open, and this script would wait for it
        with tempfile.TemporaryFile() as told, tempfile.TemporaryFile() as complained:
            claude = subprocess.Popen([shutil.which(command[0]), *command[1:]], stdin=subprocess.PIPE, stdout=told, stderr=complained, cwd=folder,
                                      env={**clean(home, room / "git"), "TEMP": str(temp), "TMP": str(temp)})
            late = False
            try:
                claude.communicate(prompt.encode(), timeout=LIMIT)
            except subprocess.TimeoutExpired:
                late = True
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(claude.pid)], capture_output=True)  # with everything that it started
                claude.wait()
            told.seek(0), complained.seek(0)
            written = [f.read() for f in (told, complained)]
        asked_for = json.dumps({"prompt": prompt, "command": command, "servers.json": {"mcpServers": server}, "ran into the limit": late})
        log.write_bytes(b"\n".join([asked_for.encode(), written[0], b"--- stderr", written[1]]))  # before anything reads it, so that a surprise is kept too
        stdout, stderr = (w.decode("utf-8", "replace") for w in written)
        lines = stdout.split("\n")[:-1] if late else stdout.split("\n")  # a killed session's last line may be cut off
        events = [json.loads(line) for line in lines if line.startswith("{")]
        first = next((e for e in events if e.get("subtype") == "init"), {})
        if events:
            out["loaded"] = loaded(first, list(server))
        if late:
            return {**out, **{k: v for k, v in counted(events).items() if k in ("requests", "failed")}, "said": f"nothing after {LIMIT} s"}
        results = [e for e in events if e["type"] == "result"]  # a sub-agent that ends late adds one
        if not results or results[-1].get("is_error"):
            return {**out, "error": nameless(stdout)[-800:] + nameless(stderr)[-800:]}  # not an answer: to be asked again
        last = results[-1]
        answers = answer_in(last["result"], want)
        use = last["modelUsage"].values()  # "usage" leaves out the sub-agents
        seconds = sum(r["duration_ms"] for r in results) / 1000
        return {**out, "right": mark(name, answers), "seconds": seconds, "seconds_outside_the_ai": max(0, seconds - last["duration_api_ms"] / 1000), **counted(events),
                "denied": list({d["tool_use_id"]: d["tool_name"] for r in results for d in r.get("permission_denials", [])}.values()),
                "tokens_read": sum(u["inputTokens"] + u["cacheReadInputTokens"] + u["cacheCreationInputTokens"] for u in use), "tokens_written": sum(u["outputTokens"] for u in use),
                "usd": last["total_cost_usd"], "said": answers or nameless(last["result"])[-300:], "model": first.get("model"), "claude_code": first.get("claude_code_version")}
    except Exception as odd:  # such as output of Claude Code that is not as we know it: a row, so that the run ends in order
        return {**out, "error": nameless(f"the session could not be run or read, see the log: {odd!r}")}
    finally:
        shutil.rmtree(room, ignore_errors=True)
        if room.exists():
            print(f"could not remove all of {room.name} in the temp folder", flush=True)
        for place, also in outside.items():
            left = named(events, set(os.listdir(place)) - had[place], place, also) if place.is_dir() else []
            out["left_in_temp"] += [nameless(n) for n in left]
            if left:
                print(f"{name}, {way}: may have left this in {place}, look at it: {', '.join(left)}", flush=True)


def named(events, new, temp, also=()):
    """Of the new entries of a folder that sessions share, such as the temp folder, those that the session's log names as a path,
    in what it gave its tools or got from them. Another session's folder does not count."""
    def texts(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, (dict, list)):
            for part in value.values() if isinstance(value, dict) else value:
                yield from texts(part)

    given = [c.get("input") or c.get("content") for e in events if e.get("type") in ("assistant", "user")
             for c in e["message"]["content"] if isinstance(c, dict) and c["type"] in ("tool_use", "tool_result")]
    given = re.sub(r"\\+", "/", "\n".join(texts(given))).lower()
    windows = temp.as_posix().lower()
    folders = "|".join(map(re.escape, [windows, "/" + windows.replace(":", ""), *also]))  # as Windows and as Git Bash write it
    return sorted(n for n in new if not n.startswith(ROOM) and re.search(rf"(?:{folders})/{re.escape(n.lower())}(?![\w.~-])", given))


def clean(home, git):
    """A session's variables, the same for every way: of this PC's only those in KEPT, a search path without SkimViewer, CAD
    programs and what lies beside claude.exe, the Git in the folder git, and the Python in the folder home, which pip cannot leave."""
    windows = os.environ["SystemRoot"]
    path = [str(home / "Scripts"), rf"{windows}\System32", rf"{windows}\System32\WindowsPowerShell\v1.0", windows, str(git / "cmd")]
    kept = {key: os.environ[key] for key in KEPT if key in os.environ}
    # HOME: Git Bash then reads no profile, which could put another Python first
    return {**kept, **SET, "PATH": os.pathsep.join(path), "HOME": str(home), "VIRTUAL_ENV": str(home), "PIP_CACHE_DIR": str(home / "pip-cache"),
            "CLAUDE_CODE_GIT_BASH_PATH": str(git / "bin" / "bash.exe")}


def middle(rows, key):
    return statistics.median(r[key] for r in rows)


def show(rows, version):
    good = [r for r in rows if "error" not in r]
    ways = dict.fromkeys(r["way"] for r in rows)
    levels = [level for level in LEVELS if any(r.get("level") == level for r in rows)]  # version 1 had none
    apart = ["all but material"] if any(r["question"] == "material" for r in rows) else []  # SkimViewer learned to list notes because of it
    for name in [*dict.fromkeys(r["question"] for r in rows), *levels, "all", *apart]:
        for way in ways:
            some = [r for r in good if r["way"] == way and (name in (r["question"], r.get("level"), "all") or name in apart and r["question"] != "material")]
            full = [r for r in some if "steps" in r]
            if full:
                seen = [r for r in some if "requests" in r]  # older results have neither
                more = f"{middle(seen, 'requests'):.0f}, failed calls {sum(r['failed'] for r in seen)}" if seen else "-, failed calls -"
                print(f"{name:16} {way:13} right {sum(r['right'] for r in some)} of {len(some)}, {middle(some, 'seconds'):.1f} s ({min(r['seconds'] for r in some):.1f} to {max(r['seconds'] for r in some):.1f}), "
                      f"{middle(full, 'steps'):.0f} steps, tokens read {middle(full, 'tokens_read'):.0f}, written {middle(full, 'tokens_written'):.0f}, requests {more}")
    if any("refused" in r for r in rows):
        print("sessions refused for what they had loaded:", ", ".join(f"{way} {sum(r.get('refused', 0) for r in rows if r['way'] == way)}" for way in ways))
        print("sessions that ran into the limit:", ", ".join(f"{way} {sum(str(r.get('said')).startswith('nothing after') for r in rows if r['way'] == way)}" for way in ways))
    count = {way: sum(r["way"] == way for r in good) for way in ways}
    if len(set(count.values())) > 1:
        print("NOT THE SAME NUMBER OF SESSIONS FOR EVERY WAY:", count)
    print(len(rows), "sessions,", len(rows) - len(good), "of them failed and do not count;", f"version {version} of the questions; {sum(r.get('usd', 0) for r in rows):.2f} dollars at list price")


def main():
    if sys.argv[1:] == ["marks"]:
        return check()
    if sys.argv[1:2] in (["show"], ["join"]):
        *out, first = sys.argv[2:4] if sys.argv[1] == "join" else sys.argv[2:3]
        runs = [json.loads(Path(f).read_text("utf-8")) for f in [first, *sys.argv[3 + len(out):]]]
        assert len({json.dumps([r["version"], r["model"], r["effort"], r["programs"], r.get("started")]) for r in runs}) == 1, "these runs asked other questions or used other programs"
        rows = [{**r, "right": "error" not in r and mark(r["question"], r.get("said"), run["version"])} for run in runs for r in run["sessions"]]  # as this script marks now
        for file in out:
            Path(file).write_text(json.dumps({**runs[0], "sessions": rows}, indent=1), "utf-8")
        return show(rows, runs[0]["version"])
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exe", nargs="+", type=lambda p: Path(p).resolve(strict=True))
    parser.add_argument("--nist", type=Path, required=True)
    parser.add_argument("--models", type=Path, default=HERE.parents[1] / "skimviewer/benchmarks", help="from the repository skimviewer, which should be beside this one")
    parser.add_argument("--ways", default="alone,picture,skimviewer")
    parser.add_argument("--questions", default=",".join(QUESTIONS))
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--most", type=int, help="no more sessions than this are started, those asked again included. Default: one for each way, question and repeat")
    parser.add_argument("--out", type=Path, default=HERE / "results")
    args = parser.parse_args()
    ways = {w: args.exe[0] for w in args.ways.split(",") if w != "skimviewer"}
    if "skimviewer" in args.ways.split(","):
        ways |= {"skimviewer" if i == 0 else f"skimviewer {i + 1}": exe for i, exe in enumerate(args.exe)}
    libraries = "OCP cadquery build123d FreeCAD OCC trimesh meshio steputils gmsh".split()
    installed = next(p for p in Path(shutil.which("git")).parents if (p / "usr/bin/bash.exe").exists())
    look = subprocess.run([sys.executable, "-c", f"import importlib.util as u; print([m for m in {libraries} if u.find_spec(m)])"], capture_output=True, text=True, env=clean(Path(sys.prefix), installed), check=True).stdout.strip()
    check()
    assert look == "[]", f"this Python has CAD libraries, so the AI alone would not be alone: {look}"
    places = [HERE / "models", args.models / "stl", args.nist]
    for files, *_ in QUESTIONS.values():
        assert all(any((p / f).exists() for p in places) for f in files), files
    copy = Path(tempfile.mkdtemp(prefix=ROOM))  # what each session's Git is hard links to
    atexit.register(shutil.rmtree, copy, True)
    shutil.copytree(installed, copy / "git")
    rows, first = [], {}
    when = datetime.datetime.now()
    logs = args.out / f"{when:%Y-%m-%d-%H%M}"
    logs.mkdir(parents=True, exist_ok=True)
    about = {"version": VERSION, "model": MODEL, "effort": EFFORT, "date": f"{when:%Y-%m-%d %H:%M}", "programs": {w: {"file": e.name, "sha256": hashlib.sha256(e.read_bytes()).hexdigest(),
             "version": subprocess.run([e, "--version"], capture_output=True, text=True).stdout.strip()} for w, e in ways.items() if w.startswith("skimviewer")}}
    about |= {"started": {"flags": FLAGS, "environment": SET}, "claude_code": subprocess.run([shutil.which("claude"), "--version"], capture_output=True, text=True).stdout.strip(), "loaded": first}
    order, questions = random.Random(), args.questions.split(",")
    asks = [(turn, name) for turn in range(args.repeat) for name in order.sample(questions, len(questions))]
    most = len(asks) * len(ways) if args.most is None else args.most
    started, stop = itertools.count(), []  # why no further session may start

    def may():
        if not stop and next(started) >= most:
            stop.append(f"{most} sessions have been started, which is the limit (--most)")
        return not stop

    def one(way, turn, name):
        row = asked(lambda attempt: session(name, way, ways[way], places, logs / f"{turn}_{name}_{way}_{attempt}.log".replace(" ", "-"), copy / "git"), way, first, may)
        if row and "error" in row:
            stop.append(f"{name}, {way}: {row['error']}")
        return row

    for turn, name in asks:
        if stop:
            break
        with ThreadPoolExecutor(len(ways)) as pool:  # all ways at the same moment, so that a slow hour hits them all
            for row in filter(None, pool.map(lambda way: one(way, turn, name), ways)):
                rows.append({"turn": turn, **row})
                print(turn, f"{name}, {row['way']}: {'ERROR ' + row['error'] if 'error' in row else 'right' if row['right'] else 'wrong'} {row['seconds']:.1f} s", row.get("tools", ""), "" if row["right"] else row.get("said", ""), flush=True)
        if (turn, name) == asks[0]:  # to be looked at before the rest runs
            print("loaded, by way:", json.dumps(first, indent=1), flush=True)
        logs.with_suffix(".json").write_text(json.dumps({**about, "sessions": rows}, indent=1), "utf-8")  # at once, because sessions cost something
    show(rows, VERSION)
    if stop:
        sys.exit(f"stopped: {stop[0]}")


if __name__ == "__main__":
    main()
