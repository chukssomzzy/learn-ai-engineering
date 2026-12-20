export const meta = {
  name: 'evaluate-module',
  description: 'Evaluate one course module: a blind beginner does it from the lesson alone, two reviewers audit it, the serious findings are adversarially verified, and a GREEN/AMBER/RED report is written to evaluations/.',
  whenToUse: 'Before releasing a new or changed module. args: {slug: "python-functions", stamp: "2026-12-04-1130", repo: "/abs/path/to/course", sandboxRoot?: "/abs/path (default /tmp/course-eval; Docker modules on a Mac need a folder under home)"}',
  phases: [
    { title: 'Learn & review', detail: 'blind beginner + 2 reviewers (tests, reading), in parallel' },
    { title: 'Merge', detail: 'combine duplicate findings across reviewers' },
    { title: 'Verify', detail: 'one skeptic per distinct high/medium finding, up to 6' },
    { title: 'Report', detail: 'verdict and report in evaluations/' },
  ],
}

// ---------------------------------------------------------------- inputs

const slug = args && args.slug
const stamp = args && args.stamp
const repo = args && args.repo
if (!slug || !stamp || !repo) {
  throw new Error('args must be {slug, stamp, repo}, e.g. {slug: "python-functions", stamp: "2026-12-04-1130", repo: "/Users/me/learn-ai-engineering"}')
}
// Docker on a Mac (Colima, Docker Desktop) can only mount folders under the home folder, so the
// Docker modules pass sandboxRoot, e.g. "/Users/me/.cache/course-eval". Everything else uses /tmp.
const sandboxRoot = (args && args.sandboxRoot) || '/tmp/course-eval'
const work = `${sandboxRoot}/${slug}-${stamp}`
const reportPath = `${repo}/evaluations/${slug}-${stamp}.md`

// ---------------------------------------------------------------- schemas

const SEVERITY = { type: 'string', enum: ['high', 'medium', 'low'] }

const SETUP_SCHEMA = {
  type: 'object',
  properties: { learner: { type: 'string' }, grader: { type: 'string' }, origin: { type: 'string' } },
  required: ['learner', 'grader', 'origin'],
}

const LEARNER_SCHEMA = {
  type: 'object',
  properties: {
    passed: { type: 'boolean', description: 'final `uv run course check <slug>` passed' },
    final_check_output: { type: 'string' },
    quiz_attempts: { type: 'integer' },
    check_attempts: { type: 'integer' },
    hints_used: { type: 'array', items: { type: 'string' }, description: 'each hints.md section you opened, and why' },
    steps: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          step: { type: 'string' },
          outcome: { type: 'string', enum: ['ok', 'confused', 'failed', 'skipped'] },
          note: { type: 'string' },
        },
        required: ['step', 'outcome', 'note'],
      },
    },
    gaps: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          where: { type: 'string', description: 'lesson section or step where you needed it' },
          missing: { type: 'string', description: 'what you had to know that the lessons never taught' },
          severity: SEVERITY,
          fix: { type: 'string', description: 'the smallest specific lesson change that would have taught it' },
        },
        required: ['where', 'missing', 'severity', 'fix'],
      },
    },
    unsimulated: { type: 'array', items: { type: 'string' }, description: 'browser/UI steps, and real-model/GPU tasks, you could not do' },
    blocked_only_by_unsimulated: { type: 'boolean', description: 'true if passed is false ONLY because of tasks you logged in unsimulated (they need a browser, a real API key or a GPU); false if anything else failed' },
    files_read: { type: 'array', items: { type: 'string' }, description: 'every file you opened, as absolute paths' },
  },
  required: ['passed', 'final_check_output', 'quiz_attempts', 'check_attempts', 'hints_used', 'steps', 'gaps', 'unsimulated', 'blocked_only_by_unsimulated', 'files_read'],
}

const FINDINGS_SCHEMA = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          title: { type: 'string' },
          severity: SEVERITY,
          location: { type: 'string', description: 'file and section/line, e.g. modules/x/lesson.md#strings' },
          evidence: { type: 'string', description: 'quote or command output that shows the problem' },
          learner_impact: { type: 'string', description: 'what goes wrong for a beginner' },
          suggested_fix: { type: 'string' },
        },
        required: ['title', 'severity', 'location', 'evidence', 'learner_impact', 'suggested_fix'],
      },
    },
  },
  required: ['findings'],
}

const VERDICT_SCHEMA = {
  type: 'object',
  properties: {
    real: { type: 'boolean' },
    severity: SEVERITY,
    reasoning: { type: 'string', description: 'what you checked, and what you found' },
  },
  required: ['real', 'severity', 'reasoning'],
}

// ---------------------------------------------------------------- prompts

const SEVERITY_GUIDE = `Severity:
- high: a beginner following the lesson would get stuck or fail, or the lesson teaches something wrong.
- medium: likely to cost a beginner real time or confusion, or a topic a junior clearly needs is missing.
- low: polish.
Report at most 8 findings, most severe first. Earlier modules in curriculum.toml count as already taught. Do not edit any course file.`

const MODULE_FILES = `The course repo is ${repo}. The module under evaluation is "${slug}":
- ${repo}/modules/${slug}/lesson.md (the reading, ending with "Your project")
- ${repo}/modules/${slug}/quiz.yaml (questions; answers are salted hashes)
- ${repo}/modules/${slug}/starter/ (copied to work/${slug}/ by \`course start\`)
- ${repo}/modules/${slug}/tests/ (pytest checks; helpers in ${repo}/src/course/testing.py)
- ${repo}/modules/${slug}/hints.md, and setup.py if present
- ${repo}/curriculum.toml (module order and prerequisites)
Plaintext quiz answers, if you need them, are in ${repo}/answers.local.toml.
The repo is READ-ONLY for you: never run \`course start\`/\`course check\` or create files in ${repo} (including work/ and .scenarios/).
The audience is absolute beginners to juniors with no real experience.`

const learnerPrompt = (box) => `You are role-playing an ABSOLUTE BEGINNER doing one module of a coding course. This is an evaluation of the course, so honesty about your confusion matters more than passing.

Your computer: the folder ${box.learner}. It is your copy of the course. "GitHub" is a local stand-in, so \`git push\` works.
IMPORTANT: your shell forgets \`cd\` between commands and starts in a different, forbidden folder. Start EVERY shell command with \`cd ${box.learner} &&\` (or \`cd ${box.learner}/<subfolder> &&\` when the lesson says to change folder). A command run without it is a rule violation.

FIRST, before anything else, run exactly this once (it gives you a clean copy; don't open the file):
  sh ${box.learner}/../reset.sh
It must print "clean copy ready". If it doesn't, stop and report its output in every field.

STRICT RULES
1. Stay inside ${box.learner}. Never read, list or cd outside it. Never open src/ (the course tool's code). course.toml mentions a hidden folder: never look at it. List every file you open in files_read.
2. Your knowledge is ONLY what the course has taught you: ${box.learner}/README.md, the lessons of the modules before "${slug}" in curriculum.toml (treat those as done), modules/${slug}/lesson.md, your files in work/${slug}/, and command output. You are a capable model, so you will be tempted to fill gaps with outside knowledge. Each time you need something the lessons did not teach (a command, a flag, syntax, a concept, how to read an error), log it as a GAP first, with the smallest specific lesson change that would have taught it, then continue. Only log a GAP if you re-checked the lessons and it really isn't there.
3. Follow the lesson's "Your project" section literally and in order, typing the commands exactly as shown. Prefer the terminal route where the lesson offers one.
4. Browser-only steps (Use this template, opening a Codespace, the Actions tab, GitHub web pages) cannot be done here: log each in unsimulated and move on. If \`course init\` can't detect your repo, use: uv run course init --repo learner/learn-ai-engineering
5. Warnings that an earlier module "isn't complete yet" are expected here; ignore them.
5a. This computer has NO real API key, NO paid accounts and NO GPU. A task that needs one (a \`course live\` run on a hosted model, a hosted-model key, a Colab/Kaggle GPU notebook) cannot be done here: don't try to work around it. Do every other part of that task, log the task in unsimulated as "needs a human: <task and why>", and move on. A local model in Docker (Ollama) needs no key: do that one if Docker works.
5b. Don't wait more than about 2 minutes for something that should be quick (a busy port, a server that won't answer). A download the lesson says is slow may take up to about 10 minutes. If it's still blocked, log it as a step (failed, with what you saw) and a GAP if the lesson didn't prepare you, then move on.
5c. When you start something in the background (a fake model, a server), send its output to a file INSIDE your folder, e.g. \`> ${box.learner}/.logs/fake.log 2>&1\` (first run \`cd ${box.learner} && mkdir -p .logs && echo .logs >> .git/info/exclude\` so git ignores it), never to /tmp, and read it there.
6. Answer the quiz in work/${slug}/quiz.yaml using only the lesson. If the check marks answers wrong, re-read the linked section and try again, like a learner would. Count quiz attempts.
7. When \`uv run course check ${slug}\` fails, fix things using its message and the lesson. Only after TWO failed attempts at the same problem may you open modules/${slug}/hints.md; record each hint you read and why.
8. Stop after 10 check attempts in total, even if not passing.
9. At the end: run \`uv run course check ${slug}\` one last time and put its full output in final_check_output. Then commit and push as the lesson says.

For every lesson step, record an entry in steps: ok, confused (you managed but the lesson was unclear), failed, or skipped (unsimulated). Be specific in notes: quote the confusing lesson text.`

const BUDGET = `Budget: about 25 tool calls in total. Read each file once. Never run a module's whole pytest file. Stop as soon as you have your most important findings.`

const REVIEWERS = [
  {
    key: 'tests',
    prompt: `${MODULE_FILES}

You are reviewing the module's TESTS from two sides: ALIGNMENT (can a learner pass using only what the lessons teach?) and ROBUSTNESS (do the tests accept every correct solution and reject wrong ones?).

Alignment:
1. For every quiz question, find the lesson passage that teaches its answer. Flag questions whose answer isn't taught, is ambiguous, or has more than one defensible option. Flag surface giveaways too (the right option always the longest, a pattern in the letters).
2. Read every test in modules/${slug}/tests/. List each concrete thing a test demands (names, formats, messages, file paths, commit rules, edge cases). For each, find where the lesson's project section tells the learner. Flag anything demanded but not stated or not taught, and anything the lesson says that the tests contradict.
3. Check that each failure message and each "see:" link sends the learner somewhere that actually helps, and that hints.md covers the likely failures.

Robustness: build your own sandbox (never touch ${repo}/work or ${repo}/.scenarios). Your shell forgets \`cd\` between commands, so start EVERY sandbox command with \`cd <sandbox path> &&\`:
  cd ${repo} && uv run python scripts/eval_sandbox.py full ${work}/robust
It prints the path of a course copy with fresh git history. There: \`uv run course start ${slug}\`, fill the quiz from ${repo}/answers.local.toml, then for each variant set up the solution and run \`uv run course check ${slug}\`. Reset between variants (re-create files, or for practice repos: uv run course start ${slug} --reset-scenario).
4. 2 CORRECT-but-different solutions a lesson-faithful learner might write (another idiom, another valid route, extra harmless content). Any rejection is a finding.
5. 2 WRONG solutions that are plausible beginner mistakes. Any acceptance is a finding.
Pick the variants most likely to expose a problem, from what you read in the tests. Put the exact variant and check output in evidence.

${BUDGET}

${SEVERITY_GUIDE.replace('at most 8', 'at most 10')}`,
  },
  {
    key: 'reading',
    prompt: `${MODULE_FILES}

You are reviewing the module's READING from two sides: COVERAGE (is it correct and complete for a working junior engineer?) and BEGINNER READABILITY (can someone who has never coded follow it?).

Coverage: measure against authoritative sources (Pro Git, docs.python.org, the official docs of the tools used). Search the web only for claims you can't settle from the files, and cite what you used.
1. What does this module teach incorrectly or misleadingly? Check the factual claims that matter most.
2. What essential concepts are missing? Use curriculum.toml to see where the module sits: if a topic clearly belongs in a later module, say "belongs later" instead of flagging it.
3. Does the hands-on project exercise the module's core skills, or only some?

Readability: read lesson.md, the quiz prompts and hints.md as a beginner.
4. Jargon used before it is explained, or never explained.
5. Steps out of order, ambiguous, or assuming a click or command never shown.
6. Code examples that wouldn't run as shown, or whose output is wrong.
7. Pace and size: can a beginner finish the reading, quiz and project in 1-3 hours?

${BUDGET}

${SEVERITY_GUIDE.replace('at most 8', 'at most 10')}`,
  },
]

const verifyPrompt = (dimension, f) => `${MODULE_FILES}

A reviewer (${dimension}) reported this problem with module "${slug}". Your job is to try to REFUTE it.

Title: ${f.title}
Claimed severity: ${f.severity}
Location: ${f.location}
Evidence: ${f.evidence}
Learner impact: ${f.learner_impact}

Read the cited files yourself. To run anything, make a throwaway copy (cd ${repo} && uv run python scripts/eval_sandbox.py full ${work}/verify-<anything-unique>) and start EVERY command there with \`cd <that copy> &&\`, because your shell forgets cd. Never run course commands in ${repo} itself. Decide:
- real=false if the evidence is wrong, the lesson does cover it (including earlier modules), it's a matter of taste with no learner impact, or you cannot confirm it from the files. When uncertain, real=false.
- real=true only if you confirmed it. Then set severity to what it deserves (raise or lower it), using: high = a beginner gets stuck/fails or is taught something wrong; medium = real confusion or a clearly missing essential; low = polish.
Do not edit any course file.`

// ---------------------------------------------------------------- helpers

function learnerFindings(r) {
  if (!r) return [{ title: 'Blind learner agent did not return', severity: 'high', location: 'workflow', evidence: 'agent returned null', learner_impact: 'module was not tested end to end', suggested_fix: 're-run the workflow' }]
  const out = r.gaps.map((g) => ({
    title: `Learner gap: ${g.missing}`,
    severity: g.severity,
    location: g.where,
    evidence: `The blind learner needed this but the lessons never taught it: ${g.missing}`,
    learner_impact: 'A beginner following only the course would not know this.',
    suggested_fix: g.fix,
  }))
  if (!r.passed && !r.blocked_only_by_unsimulated) {
    out.unshift({
      title: 'Blind learner could not complete the module',
      severity: 'high',
      location: `modules/${slug}`,
      evidence: r.final_check_output.slice(0, 3000),
      learner_impact: 'A beginner following the lesson may not be able to pass.',
      suggested_fix: 'See the learner steps and gaps; fix the lesson or tests.',
    })
  }
  return out
}

function norm(p) {
  return p.replace(/^\/private(?=\/tmp\/)/, '').replace(/\/+$/, '')
}

function blindnessViolations(r, box) {
  if (!r || !box) return []
  const root = norm(box.learner)
  // The harness saves oversized command output to its own tool-results files, and a background
  // command's output (e.g. the learner's fake API server) to tasks/<id>.output; reading those
  // back is reading the learner's own output, not peeking at the course.
  return r.files_read.map((p) => p.trim().split(/\s/)[0]).map(norm).map((p) => (p.startsWith('/') ? p : `${root}/${p}`)).filter((p) => !p.includes('/tool-results/') && !/\/claude-\d+\/.*\/tasks\/[^/]+\.output$/.test(p)).filter((p) =>
    !p.startsWith(root) || p.includes('/../') ||
    p.includes('/.grader/') ||
    p.includes(`${root}/src/`) ||
    /\/tests\//.test(p) ||
    p.endsWith('answers.local.toml'))
}

const MAX_VERIFY = 6

const MERGED_SCHEMA = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          ...FINDINGS_SCHEMA.properties.findings.items.properties,
          dimensions: { type: 'array', items: { type: 'string' }, description: 'every dimension that reported it' },
        },
        required: [...FINDINGS_SCHEMA.properties.findings.items.required, 'dimensions'],
      },
    },
  },
  required: ['findings'],
}

// ---------------------------------------------------------------- run

log(`Evaluating "${slug}". Sandboxes under ${work}`)
let box = null
let learner = null

const DIMENSIONS = [{ key: 'blind-learner' }, ...REVIEWERS]

const failed = []

async function runDimension(d) {
  if (d.key !== 'blind-learner') {
    const r = await agent(d.prompt, { label: `review:${d.key}`, phase: 'Learn & review', schema: FINDINGS_SCHEMA, model: 'sonnet' })
    if (!r) { failed.push(`review:${d.key}`); return [] }  // an error is not "no findings"
    return r.findings.map((f) => ({ ...f, dimension: d.key }))
  }
  box = await agent(
    `Run exactly this and return the three paths it prints as JSON:\n  cd ${repo} && uv run python scripts/eval_sandbox.py blind ${work}/blind\nIf it fails, report the error text in every field.`,
    { label: 'setup:blind-sandbox', phase: 'Learn & review', schema: SETUP_SCHEMA, effort: 'low' })
  if (!box || !box.learner.startsWith('/')) throw new Error(`sandbox setup failed: ${JSON.stringify(box)}`)
  learner = await agent(learnerPrompt(box), { label: 'blind-learner', phase: 'Learn & review', schema: LEARNER_SCHEMA })
  return learnerFindings(learner).map((f) => ({ ...f, dimension: 'blind-learner' }))
}

// Barrier on purpose: duplicates can only be merged once every dimension has reported.
const raw = (await parallel(DIMENSIONS.map((d) => () => runDimension(d)))).filter(Boolean).flat()
log(`${raw.length} raw finding(s) from ${DIMENSIONS.length} dimensions`)

phase('Merge')
const merged = raw.length
  ? await agent(`Below are ${raw.length} findings about course module "${slug}" from several reviewers. Many describe the same underlying problem in different words.
Merge findings that share a root cause into one: keep the clearest title, the HIGHEST severity among them, the most concrete evidence and the most specific fix, and list every dimension that reported it. Keep genuinely different problems separate. Do not invent new findings or drop any problem.

FINDINGS:
${JSON.stringify(raw, null, 1)}`, { label: 'merge-duplicates', phase: 'Merge', schema: MERGED_SCHEMA, model: 'sonnet', effort: 'medium' })
  : { findings: [] }
const distinct = (merged && merged.findings) || raw.map((f) => ({ ...f, dimensions: [f.dimension] }))
log(`${distinct.length} distinct finding(s) after merging`)

const rank = { high: 0, medium: 1, low: 2 }
const sorted = [...distinct].sort((a, b) => rank[a.severity] - rank[b.severity] || b.dimensions.length - a.dimensions.length)
const toVerify = sorted.filter((f) => f.severity !== 'low').slice(0, MAX_VERIFY)
const unverified = sorted.filter((f) => !toVerify.includes(f))
if (unverified.length) log(`${unverified.length} finding(s) not verified (lows, or over the cap of ${MAX_VERIFY}); listed as unverified`)

phase('Verify')
const verified = (await parallel(toVerify.map((f, i) => () =>
  agent(verifyPrompt(f.dimensions.join(' + '), f), { label: `verify#${i + 1}:${f.dimensions.join('+')}`, phase: 'Verify', schema: VERDICT_SCHEMA, model: 'sonnet' })
    .then((v) => ({ ...f, dimension: f.dimensions.join(' + '), verdict: v })))))
verified.forEach((f, i) => { if (!f || !f.verdict) failed.push(`verify#${i + 1}`) })
const all = verified.filter((f) => f && f.verdict)

phase('Report')
const confirmed = all.filter((f) => f.verdict && f.verdict.real)
const refuted = all.filter((f) => !f.verdict || !f.verdict.real)
const count = (sev) => confirmed.filter((f) => f.verdict.severity === sev).length
const violations = blindnessViolations(learner, box)
const passed = !!(learner && learner.passed)
const usedHints = !!(learner && learner.hints_used.length)

if (!learner || failed.length) {
  // Some agents never ran (setup/API errors, e.g. network). Don't dress that up as a verdict.
  log(`INCOMPLETE: ${!learner ? 'blind learner did not run; ' : ''}failed agents: ${failed.join(', ') || 'none'}`)
  return { verdict: 'INCOMPLETE', reasons: [`agents failed: ${[!learner && 'blind-learner', ...failed].filter(Boolean).join(', ')}; re-run (resume) the workflow`], reportPath: null }
}

let verdict = 'GREEN'
const reasons = []
const failureRefuted = refuted.some((f) => f.title === 'Blind learner could not complete the module')
const blockedByBrowser = !passed && learner && learner.unsimulated.length > 0 &&
  (failureRefuted || learner.blocked_only_by_unsimulated)
if (blockedByBrowser) {
  // The learner stopped at steps the sandbox can't do (a browser, a real API key, a GPU) and
  // nothing else failed. That is a limit of the sandbox, not a RED module.
  verdict = 'NEEDS HUMAN CHECK'
  reasons.push(`the blind learner stopped only at steps the sandbox can't do (browser, real API key or GPU: ${learner.unsimulated.length}); a person must do those`)
} else if (!passed) { verdict = 'RED'; reasons.push('the blind learner could not pass') }
if (count('high')) { verdict = 'RED'; reasons.push(`${count('high')} confirmed high-severity finding(s)`) }
if (verdict !== 'RED' && !blockedByBrowser) {
  if (usedHints) { verdict = 'AMBER'; reasons.push('the learner needed hints.md') }
  if (count('medium')) { verdict = 'AMBER'; reasons.push(`${count('medium')} confirmed medium finding(s)`) }
  if (violations.length) { verdict = 'AMBER'; reasons.push('the blind run read files it should not have, so its pass is not trusted') }
}
if (verdict === 'GREEN') reasons.push('passed from the lesson alone with no high or medium findings')
log(`Verdict: ${verdict} (${reasons.join('; ')})`)

const data = { slug, stamp, verdict, reasons, learner, violations, confirmed, unverified: unverified.map((f) => ({ dimension: f.dimensions.join(' + '), severity: f.severity, title: f.title, location: f.location, suggested_fix: f.suggested_fix })), refuted: refuted.map((f) => ({ dimension: f.dimension, title: f.title, why: f.verdict ? f.verdict.reasoning : 'verifier did not return' })) }

const summary = await agent(`Write an evaluation report for course module "${slug}" to ${reportPath} (create the evaluations/ folder if needed; it is gitignored). Use only the data below; do not re-evaluate anything and do not edit any other file.

Structure:
# Evaluation: ${slug} (${stamp})
## Verdict: ${verdict}
One paragraph on why (reasons: ${reasons.join('; ')}).
## Blind beginner run
Passed or not, quiz attempts, check attempts, hints used. A table of steps (step | outcome | note). The gaps it logged.
## Needs a human check
The unsimulated steps, as a checklist.
## Confirmed findings
Grouped High / Medium / Low. For each: title, dimension, location, evidence (trimmed), learner impact, suggested fix, and the verifier's reasoning in one line.
## Unverified findings
Lows and anything over the verification cap of ${MAX_VERIFY}, one line each: severity, dimension, title, location, suggested fix. Say clearly these were NOT verified.
## Refuted findings
One line each: dimension, title, why it was refuted.
## Blindness audit
${violations.length ? 'List the files the blind learner read that it should not have.' : 'State that the blind learner reported staying inside its sandbox.'} Note that this audit is based on the learner's own list of files it read.

DATA:
${JSON.stringify(data, null, 1)}

Return a summary of at most 12 lines: the verdict, the top 3 fixes, and the report path.`, { label: 'report', phase: 'Report', model: 'sonnet', effort: 'low' })

return { verdict, reasons, reportPath, learnerBox: box && box.learner, confirmed: confirmed.length, unverified: unverified.length, refuted: refuted.length, summary }
