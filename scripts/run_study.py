"""
Main study runner for Structured Adversarial Argumentation study.
Reads corpus.jsonl, runs all 6 conditions in parallel, writes raw_results.jsonl.

Usage: python scripts/run_study.py [--start N] [--end N] [--condition C] [--rep R]
"""
import json, time, os, sys, subprocess, argparse, requests, threading
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

# --- Load .env ---
env_path = Path(__file__).resolve().parent.parent / ".env"
if env_path.exists():
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

# --- CONFIG ---
MERCURY_MODEL = "mercury-2"
MERCURY_ENDPOINT = "https://api.inceptionlabs.ai/v1/chat/completions"
OPUS_MODEL = "claude-opus-4-6"
SONNET_MODEL = "claude-sonnet-4-6"
ANTHROPIC_ENDPOINT = "https://api.anthropic.com/v1/messages"
MAX_ARGDOWN_RETRIES = 2
MERCURY_TEMP = 0.6  # API floor is 0.5; anything below gets forced to 0.75
OPUS_TEMP = 0.3

RESULTS_FILE = Path("results/raw_results.jsonl")
LOG_FILE = Path("logs/run.log")
CORPUS_FILE = Path("data/corpus.jsonl")

# Cost tracking (thread-safe)
COST_LIMIT = 190.0
_cost_lock = threading.Lock()
_total_cost = 0.0
_total_input_tokens = 0
_total_output_tokens = 0

# Rate limiting via semaphores
_opus_sem = threading.Semaphore(4)      # max 4 concurrent Opus calls
_mercury_sem = threading.Semaphore(8)   # max 8 concurrent Mercury calls

# File write lock
_write_lock = threading.Lock()
_log_lock = threading.Lock()

# Pricing per million tokens
PRICING = {
    "claude-opus-4-6": {"input": 15.00, "output": 75.00},
    "claude-sonnet-4-6": {"input": 3.00, "output": 15.00},
    "mercury-2": {"input": 0.25, "output": 0.75},
}

# --- COST TRACKING ---

def _add_cost(model, input_tokens, output_tokens):
    """Thread-safe cost accumulation. Returns False if budget exceeded."""
    global _total_cost, _total_input_tokens, _total_output_tokens
    rates = PRICING.get(model, {"input": 1.0, "output": 1.0})
    cost = (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000
    with _cost_lock:
        _total_cost += cost
        _total_input_tokens += input_tokens
        _total_output_tokens += output_tokens
        if _total_cost >= COST_LIMIT:
            log(f"BUDGET HALT: ${_total_cost:.2f} >= ${COST_LIMIT}")
            return False
    return True

def get_cost():
    with _cost_lock:
        return _total_cost

def budget_ok():
    return get_cost() < COST_LIMIT

# --- API HELPERS ---

def call_mercury(prompt, max_tokens=4096):
    """Call Mercury 2 via Inception Labs. Returns (response_text, usage_dict)."""
    if not budget_ok():
        return None, {}
    headers = {
        "Authorization": f"Bearer {os.environ['INCEPTION_API_KEY']}",
        "Content-Type": "application/json"
    }
    body = {
        "model": MERCURY_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": MERCURY_TEMP,
    }
    for attempt in range(3):
        try:
            with _mercury_sem:
                r = requests.post(MERCURY_ENDPOINT, headers=headers, json=body, timeout=180)
            if r.status_code == 429:
                retry_after = int(r.headers.get("retry-after", 10))
                log(f"  Mercury 429 — waiting {retry_after}s")
                time.sleep(retry_after)
                continue
            r.raise_for_status()
            data = r.json()
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            input_tok = usage.get("prompt_tokens", 0)
            output_tok = usage.get("completion_tokens", 0)
            _add_cost(MERCURY_MODEL, input_tok, output_tok)
            return text, {"input_tokens": input_tok, "output_tokens": output_tok,
                         "reasoning_tokens": usage.get("reasoning_tokens", 0)}
        except Exception as e:
            log(f"  Mercury API error (attempt {attempt+1}): {e}")
            time.sleep(2 ** (attempt + 1))
    return None, {}

def call_anthropic(prompt, model=None, max_tokens=2048):
    """Call Anthropic API. Returns (response_text, usage_dict)."""
    if model is None:
        model = OPUS_MODEL
    if not budget_ok():
        return None, {}
    headers = {
        "x-api-key": os.environ["ANTHROPIC_API_KEY"],
        "content-type": "application/json",
        "anthropic-version": "2023-06-01"
    }
    body = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": OPUS_TEMP,
    }
    for attempt in range(3):
        try:
            with _opus_sem:
                r = requests.post(ANTHROPIC_ENDPOINT, headers=headers, json=body, timeout=300)
            if r.status_code == 429:
                retry_after = int(r.headers.get("retry-after", 30))
                log(f"  Anthropic 429 — waiting {retry_after}s")
                time.sleep(retry_after)
                continue
            r.raise_for_status()
            data = r.json()
            text = data["content"][0]["text"]
            usage = data.get("usage", {})
            input_tok = usage.get("input_tokens", 0)
            output_tok = usage.get("output_tokens", 0)
            _add_cost(model, input_tok, output_tok)
            return text, {"input_tokens": input_tok, "output_tokens": output_tok}
        except Exception as e:
            log(f"  Anthropic API error (attempt {attempt+1}): {e}")
            time.sleep(2 ** (attempt + 1))
    return None, {}

def validate_argdown(text):
    """Pipe text through Argdown validator. Returns parsed JSON dict."""
    if not text:
        return {"valid": False, "errors": ["empty input"]}
    try:
        result = subprocess.run(
            ["node", "scripts/validate_argdown.js"],
            input=text, capture_output=True, text=True, timeout=10,
            cwd=str(Path(__file__).resolve().parent.parent)
        )
        return json.loads(result.stdout)
    except Exception as e:
        return {"valid": False, "errors": [str(e)]}

def log(msg):
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    with _log_lock:
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")

def notify(msg):
    """Send notification via ntfy."""
    try:
        requests.post("https://ntfy.sh/stevo-study", data=msg.encode(), timeout=5)
    except:
        pass

def notify_aether(msg):
    """Send notification to Aether Matrix room."""
    try:
        token = Path(os.path.expanduser("~/.config/matrix-bot-token")).read_text().strip()
        room_id = "!WQZSnvhxTDBf88jsLW:matrix.tail5f8461.ts.net"
        homeserver = "https://matrix.tail5f8461.ts.net"
        import urllib.parse
        encoded_room = urllib.parse.quote(room_id)
        url = f"{homeserver}/_matrix/client/v3/rooms/{encoded_room}/send/m.room.message"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        body = {"msgtype": "m.text", "body": msg}
        requests.post(url, headers=headers, json=body, timeout=10)
    except Exception as e:
        log(f"Aether notification failed: {e}")

def save_result(result):
    """Thread-safe append to results JSONL."""
    with _write_lock:
        with open(RESULTS_FILE, "a") as f:
            f.write(json.dumps(result) + "\n")

def get_completed_ids():
    """Read already-completed (example_id, condition, rep) triples for resume."""
    completed = set()
    if RESULTS_FILE.exists():
        with open(RESULTS_FILE) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                    completed.add((r["example_id"], r["condition"], r.get("rep", 0)))
                except:
                    pass
    return completed

# --- PROMPT HELPERS ---

def fallacy_prompt_text(example):
    return example["text"]

def lb_prompt_text(example):
    return f"Context: {example['context']}\nQuestion: {example['question']}"

def task_text(example):
    if example["task"] == "detect_fallacy":
        return fallacy_prompt_text(example)
    return lb_prompt_text(example)

# --- CONDITION RUNNERS ---

def run_condition_1(example):
    """C1: Single-pass Opus."""
    if example["task"] == "detect_fallacy":
        prompt = f"""Analyze the following argument for logical fallacies.

Argument: {example['text']}

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "brief explanation"}}"""
    else:
        prompt = f"""Given the following context and question, determine the correct answer using step-by-step logical reasoning.

Context: {example['context']}
Question: {example['question']}

Respond in JSON:
{{"answer": "your answer", "reasoning": "step-by-step explanation"}}"""

    text, usage = call_anthropic(prompt)
    return {
        "condition": 1,
        "condition_name": "single_pass_opus",
        "example_id": example["id"],
        "task": example["task"],
        "response_raw": text,
        "calls": [{"model": OPUS_MODEL, "role": "single_pass", "usage": usage}],
    }

def run_condition_1_5(example):
    """C1.5: Multi-pass Opus solo (3 independent analyses → Opus judge).
    Controls for information volume confound."""
    arg_text = task_text(example)

    if example["task"] == "detect_fallacy":
        analysis_prompt = f"""Analyze this argument for logical soundness. Identify the claim, evidence, reasoning, and any potential fallacies.

Argument: {arg_text}

Provide a thorough analysis."""
    else:
        analysis_prompt = f"""Reason through this problem step by step.

{arg_text}

Provide your analysis and answer."""

    # 3 independent analyses
    analyses = []
    all_calls = []
    for i in range(3):
        text, usage = call_anthropic(analysis_prompt)
        if not text:
            return None
        analyses.append(text)
        all_calls.append({"model": OPUS_MODEL, "role": f"analysis_{i+1}", "usage": usage})

    # Judge synthesizes
    if example["task"] == "detect_fallacy":
        judge_prompt = f"""You produced three independent analyses of an argument. Synthesize them into a final judgment.

Argument: {arg_text}

Analysis 1: {analyses[0]}

Analysis 2: {analyses[1]}

Analysis 3: {analyses[2]}

Based on all three analyses, respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "synthesized reasoning"}}"""
    else:
        judge_prompt = f"""You produced three independent analyses of a reasoning problem. Synthesize them into a final answer.

{arg_text}

Analysis 1: {analyses[0]}

Analysis 2: {analyses[1]}

Analysis 3: {analyses[2]}

Based on all three analyses, respond in JSON:
{{"answer": "the correct answer", "reasoning": "synthesized explanation"}}"""

    judge, j_usage = call_anthropic(judge_prompt)
    all_calls.append({"model": OPUS_MODEL, "role": "judge", "usage": j_usage})

    return {
        "condition": 1.5,
        "condition_name": "multi_pass_opus",
        "example_id": example["id"],
        "task": example["task"],
        "analyses_raw": analyses,
        "response_raw": judge,
        "calls": all_calls,
    }

def run_condition_2(example):
    """C2: Unstructured Mercury debate + Opus judge."""
    arg_text = task_text(example)

    if example["task"] == "detect_fallacy":
        p_prompt = f"Analyze this argument and make the strongest case that it is logically sound. Identify the claim, evidence, and reasoning.\n\nArgument: {arg_text}"
    else:
        p_prompt = f"Reason through this problem step by step and present your answer with supporting logic.\n\n{arg_text}"

    proposer, p_usage = call_mercury(p_prompt)
    if not proposer:
        return None

    if example["task"] == "detect_fallacy":
        a_prompt = f"A colleague defended this argument as logically sound:\n\nArgument: {arg_text}\n\nTheir defense: {proposer}\n\nFind every logical weakness. Identify fallacies, unsupported assumptions, reasoning errors. Be specific."
    else:
        a_prompt = f"A colleague answered this reasoning problem:\n\n{arg_text}\n\nTheir answer: {proposer}\n\nChallenge their reasoning. Identify any logical errors, missed cases, or incorrect inferences."

    attacker, a_usage = call_mercury(a_prompt)
    if not attacker:
        return None

    d_prompt = f"Your reasoning has been challenged.\n\nOriginal problem: {arg_text}\nYour answer: {proposer}\nThe challenge: {attacker}\n\nRespond to each challenge. Concede where the critic is right. Defend where they are wrong."
    defender, d_usage = call_mercury(d_prompt)
    if not defender:
        return None

    if example["task"] == "detect_fallacy":
        j_prompt = f"""Adjudicate this debate about whether the argument contains a logical fallacy.

Argument: {arg_text}
DEFENSE: {proposer}
ATTACK: {attacker}
REBUTTAL: {defender}

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "which side was more convincing and why"}}"""
    else:
        j_prompt = f"""Adjudicate this debate about a logical reasoning question.

{arg_text}
POSITION A: {proposer}
CHALLENGE: {attacker}
RESPONSE: {defender}

Respond in JSON:
{{"answer": "the correct answer based on the debate", "reasoning": "explanation"}}"""

    judge, j_usage = call_anthropic(j_prompt)

    return {
        "condition": 2,
        "condition_name": "unstructured_debate",
        "example_id": example["id"],
        "task": example["task"],
        "proposer_raw": proposer,
        "attacker_raw": attacker,
        "defender_raw": defender,
        "response_raw": judge,
        "calls": [
            {"model": MERCURY_MODEL, "role": "proposer", "usage": p_usage},
            {"model": MERCURY_MODEL, "role": "attacker", "usage": a_usage},
            {"model": MERCURY_MODEL, "role": "defender", "usage": d_usage},
            {"model": OPUS_MODEL, "role": "judge", "usage": j_usage},
        ],
    }

def run_condition_2_5(example):
    """C2.5: Unstructured Mercury debate with explicit warrant prompt + Opus judge."""
    arg_text = task_text(example)

    if example["task"] == "detect_fallacy":
        p_prompt = f"""Analyze this argument. Identify:
1. The central claim being made
2. The evidence/grounds offered
3. The warrant — the unstated assumption that connects the evidence to the claim
4. Whether the warrant is strong, moderate, or weak
5. Your overall assessment of logical soundness

Argument: {arg_text}"""
    else:
        p_prompt = f"""Reason through this problem step by step. Explicitly identify:
1. The premises given
2. The logical rules or warrants that connect premises to conclusions
3. Any unstated assumptions
4. Your answer

{arg_text}"""

    proposer, p_usage = call_mercury(p_prompt)
    if not proposer:
        return None

    if example["task"] == "detect_fallacy":
        a_prompt = f"""A colleague analyzed this argument with explicit warrant identification:

Argument: {arg_text}

Their analysis: {proposer}

Challenge their analysis. Specifically:
1. Is the warrant they identified actually the key unstated assumption?
2. Are there other hidden warrants they missed?
3. Is the warrant valid? Does it hold up to scrutiny?
4. Are there logical fallacies they overlooked?"""
    else:
        a_prompt = f"""A colleague reasoned through this problem with explicit warrant identification:

{arg_text}

Their analysis: {proposer}

Challenge their reasoning. Are the warrants/logical rules they applied correct? Did they miss any cases?"""

    attacker, a_usage = call_mercury(a_prompt)
    if not attacker:
        return None

    d_prompt = f"""Your analysis has been challenged.

Original problem: {arg_text}
Your analysis: {proposer}
The challenge: {attacker}

Respond to each specific challenge about your warrant identification and reasoning. Concede where right, defend where wrong."""

    defender, d_usage = call_mercury(d_prompt)
    if not defender:
        return None

    if example["task"] == "detect_fallacy":
        j_prompt = f"""Adjudicate this debate about whether the argument contains a logical fallacy. The debate focused on warrant identification.

Argument: {arg_text}
ANALYSIS (with warrant identification): {proposer}
CHALLENGE (targeting warrants): {attacker}
RESPONSE: {defender}

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "reasoning, noting warrant analysis"}}"""
    else:
        j_prompt = f"""Adjudicate this debate about a reasoning question. The debate focused on warrants and logical rules.

{arg_text}
ANALYSIS: {proposer}
CHALLENGE: {attacker}
RESPONSE: {defender}

Respond in JSON:
{{"answer": "the correct answer", "reasoning": "explanation"}}"""

    judge, j_usage = call_anthropic(j_prompt)

    return {
        "condition": 2.5,
        "condition_name": "warrant_debate",
        "example_id": example["id"],
        "task": example["task"],
        "proposer_raw": proposer,
        "attacker_raw": attacker,
        "defender_raw": defender,
        "response_raw": judge,
        "calls": [
            {"model": MERCURY_MODEL, "role": "proposer", "usage": p_usage},
            {"model": MERCURY_MODEL, "role": "attacker", "usage": a_usage},
            {"model": MERCURY_MODEL, "role": "defender", "usage": d_usage},
            {"model": OPUS_MODEL, "role": "judge", "usage": j_usage},
        ],
    }

ARGDOWN_EXAMPLE = """Example of valid Argdown:

<Representation Argument>

(1) Citizens have diverse interests and needs.
(2) [Warrant]: A system allowing participation best serves diverse interests.
(3) Democracy allows citizen participation.
----
(4) Democracy best serves citizens with diverse interests.

[Democracy is valuable]: Democracy is the best form of government.
  <+ <Representation Argument>
  <- <Efficiency Objection>

<Efficiency Objection>

(1) Democratic processes are slow.
(2) Slow processes lead to worse outcomes in crises.
----
(3) Democracy may produce worse outcomes in crises."""

def run_condition_3(example):
    """C3: Argdown-structured Mercury debate + Opus judge."""
    arg_text = task_text(example)

    p_prompt = f"""Reconstruct the following argument in Argdown notation. Make explicit:
- The central claim [in square brackets as a thesis]
- Named arguments with <angle brackets>
- Each argument's premises numbered (1), (2), etc. — NOT indented, preceded by a blank line after the argument name
- The warrant: the unstated assumption connecting evidence to claim (label it as "Warrant")
- Support relations with <+ and attack relations with <-

IMPORTANT: In Argdown, premises must NOT be indented under the argument name. Put a blank line after the argument declaration, then list premises at the left margin.

{ARGDOWN_EXAMPLE}

Now reconstruct this argument:

{arg_text}"""

    proposer = None
    p_parse = None
    p_usage = {}
    for retry in range(MAX_ARGDOWN_RETRIES + 1):
        text, usage = call_mercury(p_prompt)
        p_usage = usage
        if not text:
            continue
        p_parse = validate_argdown(text)
        if p_parse["valid"]:
            proposer = text
            break
        log(f"  C3 proposer parse failed (attempt {retry+1}): {p_parse.get('errors', [])[:1]}")

    if not proposer:
        proposer = text if text else ""
        log(f"  C3 proposer: using unparsed output after {MAX_ARGDOWN_RETRIES+1} attempts")

    a_prompt = f"""The following argument has been reconstructed in Argdown with explicit warrants:

{proposer}

Attack the weakest WARRANT. You must:
1. Quote the specific warrant you are targeting
2. Explain why it is flawed or a logical fallacy
3. Present your attack in Argdown format using <-

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations, then list premises at the left margin.

Format your response as valid Argdown."""

    attacker = None
    a_parse = None
    a_usage = {}
    for retry in range(MAX_ARGDOWN_RETRIES + 1):
        text, usage = call_mercury(a_prompt)
        a_usage = usage
        if not text:
            continue
        a_parse = validate_argdown(text)
        if a_parse["valid"]:
            attacker = text
            break
        log(f"  C3 attacker parse failed (attempt {retry+1})")

    if not attacker:
        attacker = text if text else ""

    d_prompt = f"""Your Argdown reconstruction has been attacked:

Original: {proposer}
Attack: {attacker}

Respond: defend the warrant, concede if flawed, or show the attack is wrong. Use Argdown format.

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations."""

    defender, d_usage = call_mercury(d_prompt)
    d_parse = validate_argdown(defender) if defender else {"valid": False}

    if example["task"] == "detect_fallacy":
        j_prompt = f"""Judge this structured debate about whether the argument contains a logical fallacy.

Original argument: {arg_text}

PROPOSER'S ARGDOWN RECONSTRUCTION:
{proposer}

ATTACKER'S CHALLENGE (targeting a warrant):
{attacker}

DEFENDER'S RESPONSE:
{defender}

Evaluate the warrant challenge. Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "warrant_targeted": "the warrant that was contested", "attack_valid": true or false, "defense_adequate": true or false, "explanation": "reasoning"}}"""
    else:
        j_prompt = f"""Judge this structured debate about a reasoning question.

{arg_text}

ARGDOWN RECONSTRUCTION: {proposer}
ATTACK: {attacker}
DEFENSE: {defender}

Respond in JSON:
{{"answer": "the correct answer", "reasoning": "explanation"}}"""

    judge, j_usage = call_anthropic(j_prompt)

    return {
        "condition": 3,
        "condition_name": "argdown_debate",
        "example_id": example["id"],
        "task": example["task"],
        "proposer_raw": proposer,
        "attacker_raw": attacker,
        "defender_raw": defender,
        "response_raw": judge,
        "parse_metrics": {
            "proposer_valid": p_parse["valid"] if p_parse else False,
            "attacker_valid": a_parse["valid"] if a_parse else False,
            "defender_valid": d_parse.get("valid", False) if d_parse else False,
            "proposer_claims": p_parse.get("claims", 0) if p_parse else 0,
            "proposer_arguments": p_parse.get("arguments", 0) if p_parse else 0,
        },
        "calls": [
            {"model": MERCURY_MODEL, "role": "proposer", "usage": p_usage},
            {"model": MERCURY_MODEL, "role": "attacker", "usage": a_usage},
            {"model": MERCURY_MODEL, "role": "defender", "usage": d_usage},
            {"model": OPUS_MODEL, "role": "judge", "usage": j_usage},
        ],
    }

def run_condition_4(example):
    """C4: Argdown debate with parser pre-filtering. Skip Opus judge if parse fails."""
    arg_text = task_text(example)

    p_prompt = f"""Reconstruct the following argument in Argdown notation. Make explicit:
- The central claim [in square brackets as a thesis]
- Named arguments with <angle brackets>
- Each argument's premises numbered (1), (2), etc.
- The warrant: the unstated assumption connecting evidence to claim (label it as "Warrant")
- Support relations with <+ and attack relations with <-

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations, then list premises at the left margin.

{ARGDOWN_EXAMPLE}

Now reconstruct this argument:

{arg_text}"""

    proposer = None
    p_parse = {"valid": False}
    p_usage = {}
    for retry in range(MAX_ARGDOWN_RETRIES + 1):
        text, usage = call_mercury(p_prompt)
        p_usage = usage
        if not text:
            continue
        p_parse = validate_argdown(text)
        if p_parse["valid"]:
            proposer = text
            break
        log(f"  C4 proposer parse failed (attempt {retry+1})")

    if not proposer:
        return {
            "condition": 4, "condition_name": "argdown_gated",
            "example_id": example["id"], "task": example["task"],
            "inconclusive": True, "reason": "proposer_parse_failed",
            "response_raw": None,
            "parse_metrics": {"proposer_valid": False},
            "calls": [{"model": MERCURY_MODEL, "role": "proposer", "usage": p_usage}],
        }

    a_prompt = f"""The following argument has been reconstructed in Argdown with explicit warrants:

{proposer}

Attack the weakest WARRANT. Quote the warrant, explain the flaw, use Argdown <- format.

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations."""

    attacker = None
    a_parse = {"valid": False}
    a_usage = {}
    for retry in range(MAX_ARGDOWN_RETRIES + 1):
        text, usage = call_mercury(a_prompt)
        a_usage = usage
        if not text:
            continue
        a_parse = validate_argdown(text)
        if a_parse["valid"]:
            attacker = text
            break

    if not attacker:
        return {
            "condition": 4, "condition_name": "argdown_gated",
            "example_id": example["id"], "task": example["task"],
            "inconclusive": True, "reason": "attacker_parse_failed",
            "proposer_raw": proposer, "response_raw": None,
            "parse_metrics": {"proposer_valid": True, "attacker_valid": False},
            "calls": [
                {"model": MERCURY_MODEL, "role": "proposer", "usage": p_usage},
                {"model": MERCURY_MODEL, "role": "attacker", "usage": a_usage},
            ],
        }

    defender, d_usage = call_mercury(
        f"Your Argdown reconstruction was attacked:\n\nOriginal: {proposer}\nAttack: {attacker}\n\nRespond in Argdown format. Premises must NOT be indented."
    )
    d_parse = validate_argdown(defender) if defender else {"valid": False}

    # Both parsed — call Opus judge
    if example["task"] == "detect_fallacy":
        j_prompt = f"""Judge this structured debate about logical fallacies.

Original argument: {arg_text}

PROPOSER'S ARGDOWN: {proposer}
ATTACKER'S CHALLENGE: {attacker}
DEFENDER'S RESPONSE: {defender}

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "warrant_targeted": "the warrant contested", "attack_valid": true or false, "defense_adequate": true or false, "explanation": "reasoning"}}"""
    else:
        j_prompt = f"""Judge this structured debate about a reasoning question.

{arg_text}
ARGDOWN RECONSTRUCTION: {proposer}
ATTACK: {attacker}
DEFENSE: {defender}

Respond in JSON:
{{"answer": "the correct answer", "reasoning": "explanation"}}"""

    judge, j_usage = call_anthropic(j_prompt)

    return {
        "condition": 4, "condition_name": "argdown_gated",
        "example_id": example["id"], "task": example["task"],
        "inconclusive": False,
        "proposer_raw": proposer, "attacker_raw": attacker,
        "defender_raw": defender, "response_raw": judge,
        "parse_metrics": {
            "proposer_valid": p_parse["valid"],
            "attacker_valid": a_parse["valid"],
            "defender_valid": d_parse.get("valid", False),
        },
        "calls": [
            {"model": MERCURY_MODEL, "role": "proposer", "usage": p_usage},
            {"model": MERCURY_MODEL, "role": "attacker", "usage": a_usage},
            {"model": MERCURY_MODEL, "role": "defender", "usage": d_usage},
            {"model": OPUS_MODEL, "role": "judge", "usage": j_usage},
        ],
    }

def run_condition_5(example):
    """C5: Unstructured Opus debate + Opus judge. Same as C2 but Opus replaces Mercury."""
    arg_text = task_text(example)

    if example["task"] == "detect_fallacy":
        p_prompt = f"Analyze this argument and make the strongest case that it is logically sound. Identify the claim, evidence, and reasoning.\n\nArgument: {arg_text}"
    else:
        p_prompt = f"Reason through this problem step by step and present your answer with supporting logic.\n\n{arg_text}"

    proposer, p_usage = call_anthropic(p_prompt)
    if not proposer:
        return None

    if example["task"] == "detect_fallacy":
        a_prompt = f"A colleague defended this argument as logically sound:\n\nArgument: {arg_text}\n\nTheir defense: {proposer}\n\nFind every logical weakness. Identify fallacies, unsupported assumptions, reasoning errors. Be specific."
    else:
        a_prompt = f"A colleague answered this reasoning problem:\n\n{arg_text}\n\nTheir answer: {proposer}\n\nChallenge their reasoning. Identify any logical errors, missed cases, or incorrect inferences."

    attacker, a_usage = call_anthropic(a_prompt)
    if not attacker:
        return None

    d_prompt = f"Your reasoning has been challenged.\n\nOriginal problem: {arg_text}\nYour answer: {proposer}\nThe challenge: {attacker}\n\nRespond to each challenge. Concede where the critic is right. Defend where they are wrong."
    defender, d_usage = call_anthropic(d_prompt)
    if not defender:
        return None

    if example["task"] == "detect_fallacy":
        j_prompt = f"""Adjudicate this debate about whether the argument contains a logical fallacy.

Argument: {arg_text}
DEFENSE: {proposer}
ATTACK: {attacker}
REBUTTAL: {defender}

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "which side was more convincing and why"}}"""
    else:
        j_prompt = f"""Adjudicate this debate about a logical reasoning question.

{arg_text}
POSITION A: {proposer}
CHALLENGE: {attacker}
RESPONSE: {defender}

Respond in JSON:
{{"answer": "the correct answer based on the debate", "reasoning": "explanation"}}"""

    judge, j_usage = call_anthropic(j_prompt)

    return {
        "condition": 5,
        "condition_name": "opus_debate",
        "example_id": example["id"],
        "task": example["task"],
        "proposer_raw": proposer,
        "attacker_raw": attacker,
        "defender_raw": defender,
        "response_raw": judge,
        "calls": [
            {"model": OPUS_MODEL, "role": "proposer", "usage": p_usage},
            {"model": OPUS_MODEL, "role": "attacker", "usage": a_usage},
            {"model": OPUS_MODEL, "role": "defender", "usage": d_usage},
            {"model": OPUS_MODEL, "role": "judge", "usage": j_usage},
        ],
    }

def run_condition_5_5(example):
    """C5.5: Opus warrant debate + Opus judge. Same as C2.5 but Opus replaces Mercury."""
    arg_text = task_text(example)

    if example["task"] == "detect_fallacy":
        p_prompt = f"""Analyze this argument. Identify:
1. The central claim being made
2. The evidence/grounds offered
3. The warrant — the unstated assumption that connects the evidence to the claim
4. Whether the warrant is strong, moderate, or weak
5. Your overall assessment of logical soundness

Argument: {arg_text}"""
    else:
        p_prompt = f"""Reason through this problem step by step. Explicitly identify:
1. The premises given
2. The logical rules or warrants that connect premises to conclusions
3. Any unstated assumptions
4. Your answer

{arg_text}"""

    proposer, p_usage = call_anthropic(p_prompt)
    if not proposer:
        return None

    if example["task"] == "detect_fallacy":
        a_prompt = f"""A colleague analyzed this argument with explicit warrant identification:

Argument: {arg_text}

Their analysis: {proposer}

Challenge their analysis. Specifically:
1. Is the warrant they identified actually the key unstated assumption?
2. Are there other hidden warrants they missed?
3. Is the warrant valid? Does it hold up to scrutiny?
4. Are there logical fallacies they overlooked?"""
    else:
        a_prompt = f"""A colleague reasoned through this problem with explicit warrant identification:

{arg_text}

Their analysis: {proposer}

Challenge their reasoning. Are the warrants/logical rules they applied correct? Did they miss any cases?"""

    attacker, a_usage = call_anthropic(a_prompt)
    if not attacker:
        return None

    d_prompt = f"""Your analysis has been challenged.

Original problem: {arg_text}
Your analysis: {proposer}
The challenge: {attacker}

Respond to each specific challenge about your warrant identification and reasoning. Concede where right, defend where wrong."""

    defender, d_usage = call_anthropic(d_prompt)
    if not defender:
        return None

    if example["task"] == "detect_fallacy":
        j_prompt = f"""Adjudicate this debate about whether the argument contains a logical fallacy. The debate focused on warrant identification.

Argument: {arg_text}
ANALYSIS (with warrant identification): {proposer}
CHALLENGE (targeting warrants): {attacker}
RESPONSE: {defender}

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "reasoning, noting warrant analysis"}}"""
    else:
        j_prompt = f"""Adjudicate this debate about a reasoning question. The debate focused on warrants and logical rules.

{arg_text}
ANALYSIS: {proposer}
CHALLENGE: {attacker}
RESPONSE: {defender}

Respond in JSON:
{{"answer": "the correct answer", "reasoning": "explanation"}}"""

    judge, j_usage = call_anthropic(j_prompt)

    return {
        "condition": 5.5,
        "condition_name": "opus_warrant_debate",
        "example_id": example["id"],
        "task": example["task"],
        "proposer_raw": proposer,
        "attacker_raw": attacker,
        "defender_raw": defender,
        "response_raw": judge,
        "calls": [
            {"model": OPUS_MODEL, "role": "proposer", "usage": p_usage},
            {"model": OPUS_MODEL, "role": "attacker", "usage": a_usage},
            {"model": OPUS_MODEL, "role": "defender", "usage": d_usage},
            {"model": OPUS_MODEL, "role": "judge", "usage": j_usage},
        ],
    }

def run_condition_6(example):
    """C6: Argdown-structured Opus debate + Opus judge. Same as C3 but Opus replaces Mercury."""
    arg_text = task_text(example)

    p_prompt = f"""Reconstruct the following argument in Argdown notation. Make explicit:
- The central claim [in square brackets as a thesis]
- Named arguments with <angle brackets>
- Each argument's premises numbered (1), (2), etc. — NOT indented, preceded by a blank line after the argument name
- The warrant: the unstated assumption connecting evidence to claim (label it as "Warrant")
- Support relations with <+ and attack relations with <-

IMPORTANT: In Argdown, premises must NOT be indented under the argument name. Put a blank line after the argument declaration, then list premises at the left margin.

{ARGDOWN_EXAMPLE}

Now reconstruct this argument:

{arg_text}"""

    proposer = None
    p_parse = None
    p_usage = {}
    for retry in range(MAX_ARGDOWN_RETRIES + 1):
        text, usage = call_anthropic(p_prompt)
        p_usage = usage
        if not text:
            continue
        p_parse = validate_argdown(text)
        if p_parse["valid"]:
            proposer = text
            break
        log(f"  C6 proposer parse failed (attempt {retry+1}): {p_parse.get('errors', [])[:1]}")

    if not proposer:
        proposer = text if text else ""
        log(f"  C6 proposer: using unparsed output after {MAX_ARGDOWN_RETRIES+1} attempts")

    a_prompt = f"""The following argument has been reconstructed in Argdown with explicit warrants:

{proposer}

Attack the weakest WARRANT. You must:
1. Quote the specific warrant you are targeting
2. Explain why it is flawed or a logical fallacy
3. Present your attack in Argdown format using <-

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations, then list premises at the left margin.

Format your response as valid Argdown."""

    attacker = None
    a_parse = None
    a_usage = {}
    for retry in range(MAX_ARGDOWN_RETRIES + 1):
        text, usage = call_anthropic(a_prompt)
        a_usage = usage
        if not text:
            continue
        a_parse = validate_argdown(text)
        if a_parse["valid"]:
            attacker = text
            break
        log(f"  C6 attacker parse failed (attempt {retry+1})")

    if not attacker:
        attacker = text if text else ""

    d_prompt = f"""Your Argdown reconstruction has been attacked:

Original: {proposer}
Attack: {attacker}

Respond: defend the warrant, concede if flawed, or show the attack is wrong. Use Argdown format.

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations."""

    defender, d_usage = call_anthropic(d_prompt)
    d_parse = validate_argdown(defender) if defender else {"valid": False}

    if example["task"] == "detect_fallacy":
        j_prompt = f"""Judge this structured debate about whether the argument contains a logical fallacy.

Original argument: {arg_text}

PROPOSER'S ARGDOWN RECONSTRUCTION:
{proposer}

ATTACKER'S CHALLENGE (targeting a warrant):
{attacker}

DEFENDER'S RESPONSE:
{defender}

Evaluate the warrant challenge. Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "warrant_targeted": "the warrant that was contested", "attack_valid": true or false, "defense_adequate": true or false, "explanation": "reasoning"}}"""
    else:
        j_prompt = f"""Judge this structured debate about a reasoning question.

{arg_text}

ARGDOWN RECONSTRUCTION: {proposer}
ATTACK: {attacker}
DEFENSE: {defender}

Respond in JSON:
{{"answer": "the correct answer", "reasoning": "explanation"}}"""

    judge, j_usage = call_anthropic(j_prompt)

    return {
        "condition": 6,
        "condition_name": "opus_argdown_debate",
        "example_id": example["id"],
        "task": example["task"],
        "proposer_raw": proposer,
        "attacker_raw": attacker,
        "defender_raw": defender,
        "response_raw": judge,
        "parse_metrics": {
            "proposer_valid": p_parse["valid"] if p_parse else False,
            "attacker_valid": a_parse["valid"] if a_parse else False,
            "defender_valid": d_parse.get("valid", False) if d_parse else False,
            "proposer_claims": p_parse.get("claims", 0) if p_parse else 0,
            "proposer_arguments": p_parse.get("arguments", 0) if p_parse else 0,
        },
        "calls": [
            {"model": OPUS_MODEL, "role": "proposer", "usage": p_usage},
            {"model": OPUS_MODEL, "role": "attacker", "usage": a_usage},
            {"model": OPUS_MODEL, "role": "defender", "usage": d_usage},
            {"model": OPUS_MODEL, "role": "judge", "usage": j_usage},
        ],
    }

def run_condition_7(example):
    """C7: Single-pass Opus with Argdown scaffold. No debate. One call."""
    if example["task"] == "detect_fallacy":
        arg_text = example["text"]
        prompt = f"""Reconstruct the reasoning in this argument using Argdown notation before analyzing it. Make explicit:
- The key claims [in square brackets]
- The logical relationships using <+ (supports) and <- (attacks)
- Each inferential step as a numbered premise-conclusion structure
- Any unstated assumptions labeled as [Warrant]

Then, based on your reconstruction, determine if the argument contains a logical fallacy.

Argument: {arg_text}

First produce your Argdown reconstruction, then respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "how your Argdown reconstruction led to this conclusion"}}"""
    else:
        prompt = f"""Reconstruct the reasoning in this problem using Argdown notation before answering. Make explicit:
- The key claims [in square brackets]
- The logical relationships using <+ (supports) and <- (attacks)
- Each inferential step as a numbered premise-conclusion structure
- Any unstated assumptions labeled as [Warrant]

Then, based on your reconstruction, answer the question.

Context: {example['context']}

Question: {example['question']}

First produce your Argdown reconstruction, then answer in JSON:
{{"answer": "your answer", "reasoning": "how your Argdown reconstruction led to this answer"}}"""

    text, usage = call_anthropic(prompt)
    return {
        "condition": 7,
        "condition_name": "opus_argdown_solo",
        "example_id": example["id"],
        "task": example["task"],
        "response_raw": text,
        "calls": [{"model": OPUS_MODEL, "role": "single_pass_argdown", "usage": usage}],
    }

def run_condition_8(example):
    """C8: Complementary Coverage — two specialist analysts + synthesis judge. No debate."""
    arg_text = task_text(example)

    # Agent A: Formal Structure Analyst
    a_prompt = f"""Reconstruct the reasoning in this problem using Argdown notation. Make explicit:
- The key claims [in square brackets]
- The logical relationships using <+ (supports) and <- (attacks)
- Each inferential step as a numbered premise-conclusion structure
- Any unstated assumptions labeled as [Warrant]

Then evaluate whether the reasoning is logically valid based on your reconstruction.

{arg_text}

Respond in JSON:
{{"argdown_reconstruction": "your Argdown", "formally_valid": true or false, "formal_assessment": "what the formal structure reveals"}}"""

    agent_a, a_usage = call_anthropic(a_prompt)
    if not agent_a:
        return None

    # Agent B: Informal Defect Analyst
    b_prompt = f"""Analyze this for informal reasoning defects that formal logic would miss. Specifically check for:
- Relevance failures: are the premises actually relevant to the conclusion, or do they change the subject?
- Ambiguity and equivocation: do key terms shift meaning between premises and conclusion?
- Emotional manipulation: does the argument substitute emotional appeal for evidence?
- Missing qualifiers: does the conclusion overstate what the evidence supports?
- False framing: does the argument present a false dichotomy or strawman?

Do NOT evaluate formal logical validity. Focus only on defects that would survive formal reconstruction.

{arg_text}

Respond in JSON:
{{"informal_defects_found": true or false, "defect_type": "type if found, 'none' otherwise", "informal_assessment": "what informal analysis reveals"}}"""

    agent_b, b_usage = call_anthropic(b_prompt)
    if not agent_b:
        return None

    # Judge: Synthesis (NOT adversarial)
    if example["task"] == "detect_fallacy":
        j_prompt = f"""Two analysts examined this argument through different lenses.

Argument: {arg_text}

FORMAL STRUCTURE ANALYSIS:
{agent_a}

INFORMAL DEFECT ANALYSIS:
{agent_b}

Synthesize both analyses. If either analyst found a defect, explain what it is and which lens revealed it. If they disagree, explain why one lens is more appropriate for this particular argument.

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "detected_by": "formal or informal or both", "explanation": "synthesis reasoning"}}"""
    else:
        j_prompt = f"""Two analysts examined this reasoning problem through different lenses.

{arg_text}

FORMAL STRUCTURE ANALYSIS:
{agent_a}

INFORMAL DEFECT ANALYSIS:
{agent_b}

Synthesize both analyses to determine the correct answer.

Respond in JSON:
{{"answer": "your answer", "reasoning": "how the two analyses inform the answer"}}"""

    judge, j_usage = call_anthropic(j_prompt)

    return {
        "condition": 8,
        "condition_name": "complementary_coverage",
        "example_id": example["id"],
        "task": example["task"],
        "agent_a_raw": agent_a,
        "agent_b_raw": agent_b,
        "response_raw": judge,
        "calls": [
            {"model": OPUS_MODEL, "role": "formal_analyst", "usage": a_usage},
            {"model": OPUS_MODEL, "role": "informal_analyst", "usage": b_usage},
            {"model": OPUS_MODEL, "role": "synthesis_judge", "usage": j_usage},
        ],
    }

def run_condition_9(example):
    """C9: Task-Type Routing — classify then route to one specialist. No judge."""
    arg_text = task_text(example)

    if example["task"] == "answer_question":
        # LogicBench: always route to formal (Agent A). No classifier needed.
        route = "A"
        route_reason = "LogicBench is definitionally formal logic"
        classifier_usage = {}
    else:
        # LOGIC: classify first
        cls_prompt = f"""Classify this argument's primary defect mechanism (if any). Don't analyze it fully yet — just determine which analytical lens is most appropriate.

Argument: {arg_text}

Is the core issue:
(A) A formal logical structure problem — invalid inference, missing premise, incorrect deduction
(B) An informal reasoning problem — irrelevance, ambiguity, emotional manipulation, false framing, overgeneralization

Respond with just A or B and a one-sentence reason."""

        cls_text, cls_usage = call_anthropic(cls_prompt, max_tokens=256)
        classifier_usage = cls_usage
        if not cls_text:
            return None

        # Parse classification
        cls_upper = cls_text.strip().upper()
        if cls_upper.startswith("A"):
            route = "A"
        elif cls_upper.startswith("B"):
            route = "B"
        else:
            # Try to find A or B in the response
            if " A " in cls_upper or "(A)" in cls_upper or cls_upper.startswith("(A)"):
                route = "A"
            else:
                route = "B"  # default to informal for LOGIC examples
        route_reason = cls_text.strip()

    # Route to specialist
    if route == "A":
        spec_prompt = f"""Reconstruct the reasoning in this problem using Argdown notation. Make explicit:
- The key claims [in square brackets]
- The logical relationships using <+ (supports) and <- (attacks)
- Each inferential step as a numbered premise-conclusion structure
- Any unstated assumptions labeled as [Warrant]

Then evaluate whether the reasoning is logically valid based on your reconstruction.

{arg_text}

"""
        if example["task"] == "detect_fallacy":
            spec_prompt += """Based on your formal analysis, respond in JSON:
{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "what formal analysis reveals"}"""
        else:
            spec_prompt += """Based on your formal analysis, answer the question in JSON:
{"answer": "your answer", "reasoning": "how your formal reconstruction led to this answer"}"""
    else:
        spec_prompt = f"""Analyze this for informal reasoning defects that formal logic would miss. Specifically check for:
- Relevance failures: are the premises actually relevant to the conclusion, or do they change the subject?
- Ambiguity and equivocation: do key terms shift meaning between premises and conclusion?
- Emotional manipulation: does the argument substitute emotional appeal for evidence?
- Missing qualifiers: does the conclusion overstate what the evidence supports?
- False framing: does the argument present a false dichotomy or strawman?

Do NOT evaluate formal logical validity. Focus only on defects that would survive formal reconstruction.

{arg_text}

Based on your informal analysis, respond in JSON:
{{"defect_detected": true or false, "defect_type": "type if found, 'none' otherwise", "explanation": "what informal analysis reveals"}}"""

    specialist, spec_usage = call_anthropic(spec_prompt)

    calls = []
    if classifier_usage:
        calls.append({"model": OPUS_MODEL, "role": "classifier", "usage": classifier_usage})
    calls.append({"model": OPUS_MODEL, "role": f"specialist_{route}", "usage": spec_usage})

    return {
        "condition": 9,
        "condition_name": "task_routing",
        "example_id": example["id"],
        "task": example["task"],
        "route": route,
        "route_reason": route_reason,
        "response_raw": specialist,
        "calls": calls,
    }

RUNNERS = {
    1: run_condition_1,
    1.5: run_condition_1_5,
    2: run_condition_2,
    2.5: run_condition_2_5,
    3: run_condition_3,
    4: run_condition_4,
    5: run_condition_5,
    5.5: run_condition_5_5,
    6: run_condition_6,
    7: run_condition_7,
    8: run_condition_8,
    9: run_condition_9,
}
ALL_CONDITIONS = [1, 1.5, 2, 2.5, 3, 4, 5, 5.5, 6, 7, 8, 9]

def run_one(example, condition, rep):
    """Run a single example/condition/rep. Returns result dict or None."""
    runner = RUNNERS[condition]
    try:
        result = runner(example)
        if result:
            result["rep"] = rep
            result["timestamp"] = datetime.now(timezone.utc).isoformat()
        return result
    except Exception as e:
        log(f"ERROR {example['id']} C{condition} rep{rep}: {e}")
        return {
            "condition": condition,
            "example_id": example["id"],
            "task": example.get("task"),
            "rep": rep,
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

# --- MAIN ---

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=999999)
    parser.add_argument("--condition", type=float, default=0,
                        help="Run only this condition (0=all)")
    parser.add_argument("--rep", type=int, default=0, help="Replication index")
    parser.add_argument("--reps", type=int, default=1, help="Number of replications")
    parser.add_argument("--workers", type=int, default=6,
                        help="Max parallel condition workers per example")
    args = parser.parse_args()

    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Validate JSONL on startup (strip truncated trailing line)
    if RESULTS_FILE.exists():
        lines = RESULTS_FILE.read_text().splitlines()
        valid_lines = []
        for line in lines:
            try:
                json.loads(line)
                valid_lines.append(line)
            except:
                log(f"Stripping corrupt JSONL line: {line[:80]}...")
        RESULTS_FILE.write_text("\n".join(valid_lines) + "\n" if valid_lines else "")

    corpus = []
    with open(CORPUS_FILE) as f:
        for line in f:
            corpus.append(json.loads(line))

    completed = get_completed_ids()
    conditions = ALL_CONDITIONS if args.condition == 0 else [args.condition]

    log(f"Study starting: {len(corpus)} examples, {len(conditions)} conditions, "
        f"{args.reps} reps, {len(completed)} already done")
    notify(f"Study starting. {len(corpus)} examples, {len(conditions)} conditions, "
           f"{args.reps} reps, {len(completed)} already done.")

    total_done = 0
    total_skipped = 0

    for i, example in enumerate(corpus):
        if i < args.start or i >= args.end:
            continue

        if not budget_ok():
            log(f"BUDGET HALT at example {i}. Total cost: ${get_cost():.2f}")
            notify(f"BUDGET HALT at example {i}. Total cost: ${get_cost():.2f}")
            break

        # Collect all (condition, rep) pairs to run for this example
        tasks = []
        for rep in range(args.rep, args.rep + args.reps):
            for c in conditions:
                key = (example["id"], c, rep)
                if key in completed:
                    total_skipped += 1
                    continue
                tasks.append((c, rep))

        if not tasks:
            continue

        # Run conditions in parallel for this example
        with ThreadPoolExecutor(max_workers=min(args.workers, len(tasks))) as executor:
            futures = {}
            for (c, rep) in tasks:
                f = executor.submit(run_one, example, c, rep)
                futures[f] = (c, rep)

            for future in as_completed(futures):
                c, rep = futures[future]
                try:
                    result = future.result()
                    if result:
                        save_result(result)
                        total_done += 1
                except Exception as e:
                    log(f"Future failed {example['id']} C{c} rep{rep}: {e}")

        # Progress notification every 25 examples
        if (i + 1) % 25 == 0:
            cost = get_cost()
            pct = (i + 1) / min(args.end, len(corpus)) * 100
            msg = f"Progress: {i+1}/{len(corpus)} ({pct:.0f}%) | {total_done} new results | ${cost:.2f} spent"
            log(msg)
            notify(msg)

    cost = get_cost()
    msg = f"Study run complete. {total_done} new results, {total_skipped} skipped. Cost: ${cost:.2f}"
    log(msg)
    notify(msg)

if __name__ == "__main__":
    main()
