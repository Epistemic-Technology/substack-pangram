# Judged text features: rubric

This rubric is the complete instruction set given to the model that judges stylistic features of posts.
It is fixed before any post is scored. The judge sees only a post's title and plain body text. It never
sees the publication, the author, the detection label, or any other post. Each feature is one
multiple-choice question; the same questions, with the same option definitions, are used for every
judge (Claude as the reference, Jev where it agrees with Claude).

## Instructions to the judge

You are describing the style of one piece of writing. Answer each question about the text as written.
Do not try to guess who or what wrote it, and do not let the topic, quality or your opinion of the
argument affect your answers. Choose exactly one option per question. When a case is borderline, pick
the option whose definition fits best and lower your confidence for that question. Return JSON only.

Rules that apply to every question:

- Quoted material, footnotes, image captions, embedded tweets and subscription prompts do not count.
  Judge the author's own prose.
- A device counts only when it is used as a device. A question that the text goes on to answer at
  length is not rhetorical; a list of three groceries is not a rule-of-three flourish.
- "Repeated" means three or more clearly separate instances in the text.

## Questions

### Q1. Rhetorical questions (`rhetorical_questions`)

A rhetorical question is one the author poses for effect and does not answer directly, or answers in a
single short sentence that the question was set up to deliver ("Does this matter? More than you think.").
Questions put to the reader as prompts ("What do you think? Tell me in the comments") and questions the
text then explores at length do not count.

- `none`: no rhetorical questions.
- `one_or_two`: one or two.
- `repeated`: three or more.

### Q2. Contrastive reframing (`contrastive_reframing`)

The construction that denies one framing to assert another: "It's not X. It's Y." "This isn't about X,
it's about Y." "The question isn't whether…, it's how…" "Not because…, but because…" Count it when the
negated half is a foil set up only to be replaced.

- `none`
- `present`: one or two instances.
- `repeated`: three or more.

### Q3. Rule of three (`rule_of_three`)

Deliberate triplets used for rhythm: three parallel adjectives, clauses or sentences ("faster, cheaper,
smarter"; "It changed how I work. It changed how I think. It changed how I rest."). Ordinary lists that
happen to have three items are not counted unless the parallel phrasing is plainly stylistic.

- `none`
- `occasional`: one or two.
- `pervasive`: three or more, or the device shapes most paragraphs.

### Q4. Opening (`opening`)

How the first paragraph or two begin.

- `grand_generalisation`: a sweeping claim about the world, an era, a profession or "we" ("In today's
  fast-paced world…", "We are living through a moment of…", "Every founder knows…").
- `specific`: a particular scene, moment, person, fact, number, quotation or anecdote.
- `direct`: states the post's point or purpose plainly without either of the above ("This week I want
  to talk about…", "Here are my notes on…").
- `other`: none of these fit (for example the text starts mid-stream or with housekeeping).

### Q5. Closing (`closing`)

How the final paragraph or two end, ignoring subscription prompts and sign-offs.

- `moral_summary`: a tidy uplifting or universalising lesson ("In the end, what matters is…", "The
  future belongs to those who…", "And that, perhaps, is the point.").
- `call_to_action`: asks the reader to do something specific other than subscribe or comment.
- `specific_or_abrupt`: ends on a concrete detail, a joke, an open question with no answer offered, or
  simply stops.
- `other`

### Q6. Structure (`structure`)

- `list_structured`: the body is organised as numbered or headed items, each a self-contained point.
- `mixed`: prose with some headed sections or one list that carries part of the argument.
- `prose`: continuous paragraphs, with at most incidental headings or bullets.

### Q7. Personal experience (`personal_experience`)

Whether the author narrates their own specific experience with concrete particulars (named places,
dated events, what someone said, what it felt like at the time). General statements about one's views
or habits ("I've always believed…", "I use this tool every day") do not count.

- `none`
- `brief`: one or two concrete personal moments mentioned in passing.
- `central`: the post is built around the author's narrated experience.

### Q8. Signposting (`signposting`)

Sentences that announce or manage the text rather than advance it: "In this post, I'll explore…",
"Let's dive in.", "Here's the thing:", "Let's break it down.", "First, some context." Section headings
do not count; sentences do.

- `none`
- `present`: one or two.
- `repeated`: three or more.

### Confidence

For each question, a confidence from 0 to 1 that another careful reader applying these definitions
would choose the same option.

## Output

```json
{
  "rhetorical_questions": "none | one_or_two | repeated",
  "contrastive_reframing": "none | present | repeated",
  "rule_of_three": "none | occasional | pervasive",
  "opening": "grand_generalisation | specific | direct | other",
  "closing": "moral_summary | call_to_action | specific_or_abrupt | other",
  "structure": "list_structured | mixed | prose",
  "personal_experience": "none | brief | central",
  "signposting": "none | present | repeated",
  "confidence": {"rhetorical_questions": 0.0, "...": 0.0}
}
```

## What is scored

English posts of at least 200 words whose full body was retrieved (not a paywall preview). The reference
run scores a seeded random subsample of 300 posts from each of the three populations (fully human,
fully AI, mixed), drawn without regard to publication. Any judge extended to the full set is first run
on the same 900 posts and reported with its agreement rate against the reference, feature by feature.

## What is not in the rubric, and why

Features that a script measures better than a reader are not judged: sentence and paragraph length,
punctuation rates, bullet and heading density, emoji, vocabulary lists, type-token ratio. Features that
depend on knowing the author (voice consistency across posts, factual accuracy) are out of scope for a
single-post judge. Nothing is added to this list after scoring begins; anything found later is reported
as exploratory.
