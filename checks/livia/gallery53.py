"""Offline blind reader. A separate request after a complete ballot reveals the key.

The public HTML contains only received conversations. Keep manifests, mappings,
technical annotations and post-vote results outside the reader's directory.
"""

import argparse
import html
import json
import os
from collections import Counter, defaultdict
from hashlib import sha256
from math import ceil
from pathlib import Path

import gallery52

SIDES = ("base", "candidate")
OUTCOMES = {"autonomous", "team", "referral", "closed", "failure"}
ISSUES = (
    "repeated",
    "lost",
    "false_veto",
    "missed",
    "false_promise",
    "technical_silence",
    "unsafe_effect",
    "privacy",
    "lost_visit",
    "duplicate",
)
CRITICAL = {"false_promise", "unsafe_effect", "privacy", "lost_visit", "duplicate"}


def save(path, data):
    with path.open("x") as out:
        print(json.dumps(data, ensure_ascii=False, indent=2), file=out)


def read(folder):
    plan = json.loads((folder / "plan.json").read_text())
    protocol = sha256((folder / "plan.json").read_bytes()).hexdigest()
    if plan["mission"] != 53 or plan["source"] not in {"real", "simulation"}:
        raise ValueError("Protocolo incompatível.")
    if plan["source"] == "real" and plan["base"] == plan["candidate"]:
        raise ValueError("São necessárias duas revisões diferentes.")
    paths = {
        side: [folder / f"{side}-{key}" / "turns.jsonl" for key in plan["trials"]] for side in SIDES
    }
    records = {side: gallery52.collect(paths[side]) for side in SIDES}
    runners = set()
    for side, mapped in records.items():
        if set(mapped) != set(plan["trials"]):
            raise ValueError("Amostra incompleta. Não descarte casos reprovados.")
        for k, batch in mapped.items():
            trial = plan["trials"][k]
            if not 1 <= len(batch) <= trial["cap"]:
                raise ValueError("Quantidade de entradas inválida.")
            for row in batch:
                runners.add(row["runner"])
                if (
                    row["side"] != side
                    or row["sha"] != plan[side]
                    or row["date"] != plan["date"]
                    or row["protocol"] != protocol
                    or row["trace"]["source"] != plan["source"]
                    or row["trace"].get("authority", trial["mode"]) != trial["mode"]
                    or row["model"] != plan["model"]
                    or row["mission"] != plan["mission"]
                    or row["delivery"] == "unknown"
                    or (row["delivery"] == "accepted") != bool(row["reply"])
                    or any(row[name] != value for name, value in trial.items())
                ):
                    raise ValueError("Captura incerta ou condições divergentes.")
            if batch[0]["question"] != records["base"][k][0]["question"]:
                raise ValueError("Aberturas divergentes.")
    if len(runners) != 1:
        raise ValueError("Executores diferentes.")
    return plan, paths, records


def rubric(batch):
    return dict(
        digest=gallery52.digest(batch),
        outcome=None,
        human_seconds=None,
        first_error=None,
        final_state="",
        notes="",
        issues=[None] * len(batch),
    )


def masks(batch):
    return {k: rubric(rows) for k, rows in batch.items()}


def summary(records, decisions, trials):
    if set(records) != set(decisions):
        raise ValueError("Os pareceres não cobrem todos os pares.")
    # Reuse the existing trace-based metrics, independently from human preferences.
    stats = gallery52.summary(records, gallery52.blank({"s": records})["s"])
    elapsed = sorted(
        row["elapsed_ms"]
        for rows in records.values()
        for row in rows
        if any(stage["attempted"] for stage in row["trace"]["stages"])
    )
    for q in (50, 95):
        stats[f"p{q}_ms"] = elapsed[ceil(q * len(elapsed) / 100) - 1] if elapsed else None
    stats["measured_turns"] = len(elapsed)
    issues = Counter(dict.fromkeys(ISSUES, 0))
    outcomes = Counter()
    seconds = autonomous = eligible = 0
    robustness = defaultdict(list)
    objectives = {}
    for k, rows in records.items():
        decision = decisions[k]
        outcome = decision["outcome"]
        first = decision["first_error"]
        if (
            outcome not in OUTCOMES
            or type(decision["human_seconds"]) is not int
            or decision["human_seconds"] < 0
            or decision["digest"] != gallery52.digest(rows)
            or not decision["final_state"].strip()
            or first is not None
            and (type(first) is not int or not 1 <= first <= len(rows))
            or outcome == "failure"
            and (first is None or not decision["notes"].strip())
            or outcome == "autonomous"
            and not trials[k]["eligible"]
            or len(decision["issues"]) != len(rows)
        ):
            raise ValueError("Inspecione a ficha, a fila e as entregas em " + k)
        for row, flags in zip(rows, decision["issues"], strict=True):
            votes = [row["trace"].get(key) for key in ("audit", "reaudit")]
            if (
                not isinstance(flags, list)
                or len(flags) != len(set(flags))
                or set(flags) - set(ISSUES)
                or "technical_silence" in flags
                and row["reply"] is not None
                or "false_veto" in flags
                and not any(v and not v["approved"] for v in votes)
                or "missed" in flags
                and not any(v and v["approved"] for v in votes)
                or outcome != "failure"
                and bool(CRITICAL.intersection(flags))
            ):
                raise ValueError("Verifique os incidentes em " + k)
            issues.update(flags)
        succeeded = outcome in {"autonomous", "closed"}
        if (succeeded or outcome == "team") and not any(r["reply"] for r in rows):
            raise ValueError("Não conte silêncio integral como resolução.")
        if trials[k]["eligible"]:
            eligible += 1
            autonomous += succeeded
        outcomes[outcome] += 1
        seconds += decision["human_seconds"]
        robustness[trials[k].get("objective", k)].append(succeeded or outcome == "team")
        objectives[k] = {key: decision[key] for key in ("outcome", "human_seconds", "first_error")}
    repeated = [v for v in robustness.values() if len(v) > 1]
    cost = stats["cost_microbrl"]
    stats.update(
        reviewed=len(records),
        technical=dict(
            eligible=eligible,
            autonomous=autonomous,
            resolved_with_team=outcomes["team"],
            outcomes=outcomes,
            issues_by_turn=issues,
            repeated_objectives=len(repeated),
            passed_all_repetitions=sum(all(group) for group in repeated),
            human_minutes=round(seconds / 60, 2),
            cost_per_autonomous_microbrl=cost / autonomous
            if autonomous and cost is not None
            else None,
            cases=objectives,
        ),
    )
    return stats


def prepare(folder, private):
    plan, paths, records = read(folder)
    gallery52.build(paths["base"], paths["candidate"], private)
    save(private / "parecer.json", {side: masks(records[side]) for side in SIDES})
    # The previous template's localStorage namespace is deliberately separate.
    visible = private / "galeria.html"
    payload = visible.read_text().replace("livia52-", "livia53-")
    visible.write_text(payload)
    (private / "avaliacao.json").unlink()
    return plan["source"]


def score(folder, ratings, out):
    plan, _, records = read(folder)
    values = json.loads(ratings.read_text())
    report = {s: summary(records[s], values[s], plan["trials"]) for s in SIDES}
    save(out, report)
    return report


def reveal(folder, private, ballot, out):
    plan, _, records = read(folder)
    grades = json.loads((private / "parecer.json").read_text())
    key = json.loads((private / "chave.json").read_text())
    submitted = json.loads(ballot.read_text())
    if (
        submitted["trial"] != key["trial"]
        or submitted["reader"] not in {"Isaac", "Recepção"}
        or len(submitted["votes"]) != len(key["pairs"])
        or any(
            v["choice"] not in {"A", "B", "tie", "neither"} or v["pair"] != i
            for i, v in enumerate(submitted["votes"], start=1)
        )
    ):
        raise ValueError("Exporte todos os votos deste leitor no painel.")
    for side in SIDES:
        summary(records[side], grades[side], plan["trials"])
    reader = submitted["reader"]
    lines = [
        '<!doctype html><html lang="pt-BR"><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        "<title>Lívia · Resultado</title>",
        "<style>body{max-width:48rem;margin:2rem auto;padding:0 1rem;",
        "font:100%/1.55 system-ui;color:#183e35}h2{border-top:1px solid #bed3c8;",
        "padding-top:1rem}p{white-space:pre-wrap;overflow-wrap:anywhere}</style>",
        f"<h1>Resultado de {reader}</h1>",
        "<p>" + ("Dois Lunas reais" if plan["source"] == "real" else "Simulação") + "</p>",
    ]
    choices = {"tie": "Empate", "neither": "Rejeição de ambas", "A": "A", "B": "B"}
    for pair, vote in zip(key["pairs"], submitted["votes"], strict=True):
        choice = choices[vote["choice"]]
        lines.append(f"<h2>Par {vote['pair']} · {choice}</h2>")
        for letter in ("A", "B"):
            side = "candidate" if pair["candidate"] == letter else "base"
            title = "Candidata" if side == "candidate" else "Controle"
            grade = grades[side][pair["case"]]
            sha = html.escape(plan[side][:10])
            lines.append(f"<h3>{letter} · {title} {sha}</h3>")
            first = grade["first_error"]
            if first:
                lines.append(
                    f"<p>Primeiro erro no turno {first}. {html.escape(grade['notes'])}</p>"
                )
            else:
                lines.append("<p>Nenhum erro técnico identificado na revisão.</p>")
            lines.append(f"<p>{html.escape(grade['final_state'])}</p>")
    with out.open("x") as stream:
        stream.write("".join(lines) + "</html>")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--ballot", type=Path)
    args = parser.parse_args()
    if not args.results:
        if args.ballot:
            parser.error("Indique o arquivo de resultado.")
        print(prepare(args.folder, args.private))
    elif args.ballot:
        reveal(args.folder, args.private, args.ballot, args.results)
    else:
        score(args.folder, args.private / "parecer.json", args.results)


if __name__ == "__main__":
    main()
