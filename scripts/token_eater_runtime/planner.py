from __future__ import annotations


def generate_study_plan(topic: str, language_focus: str, content_types: list[str]) -> str:
    content_scope = ", ".join(content_types)
    return f"""# Study Plan

## Topic

- Topic: {topic}
- Primary language: {language_focus}
- Content types: {content_scope}

## Stage 1: Build The Core Frame

### Subtask 1.1
- Objective: collect the core definitions, scope boundaries, and recurring terminology for {topic}
- Candidate sources: high-authority explainers, official docs, surveys, primers
- Estimated token spend: 1500
- Expected output: a concise conceptual map and key term glossary

### Subtask 1.2
- Objective: identify the major approaches, schools, or method families inside {topic}
- Candidate sources: benchmark overviews, literature reviews, comparison pieces
- Estimated token spend: 2000
- Expected output: a method taxonomy with tradeoffs

### Milestone 1
- Pass criteria: the topic can be explained through one stable framework rather than disconnected notes
- Validation method: answer a compare-and-explain prompt using only the current notebook state

## Stage 2: Gather Evidence And Cases

### Subtask 2.1
- Objective: collect strong examples, case studies, or representative artifacts
- Candidate sources: examples, demos, case reports, applied discussions
- Estimated token spend: 2500
- Expected output: a case matrix mapped back to the Stage 1 framework

### Subtask 2.2
- Objective: identify evaluation criteria, failure modes, and open disagreements
- Candidate sources: critiques, retrospectives, negative cases, benchmark discussions
- Estimated token spend: 2000
- Expected output: an evaluation lens and gap list

### Milestone 2
- Pass criteria: the system can compare options, cite evidence, and explain important tradeoffs
- Validation method: solve a realistic scenario question grounded in notebook contents

## Stage 3: Synthesize And Validate

### Subtask 3.1
- Objective: compress the strongest findings into a reusable knowledge structure
- Candidate sources: existing notebook contents, strongest shortlisted sources, prior notes
- Estimated token spend: 1500
- Expected output: a compact synthesis and decision framework

### Subtask 3.2
- Objective: validate the current understanding through application or challenge questions
- Candidate sources: notebook-grounded prompts, realistic external tasks, adversarial checks
- Estimated token spend: 1000
- Expected output: pass/fail evidence for the current milestone

### Milestone 3
- Pass criteria: the learned material supports confident explanation, comparison, and next-step guidance
- Validation method: answer top-down summary and applied test prompts under budget constraints
"""

