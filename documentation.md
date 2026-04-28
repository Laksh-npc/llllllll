# Autonomous Red-Teaming Agent for Text LLMs  
## Documentation.md

## 1. Purpose of this document

This document defines the architecture, methodology, control flow, data flow, and logging format for a **text-only autonomous red-teaming agent**. The goal is to help an implementation agent generate code later, while keeping this document focused on design and execution flow only.

The design is grounded in two ideas from the reference papers:

1. **RedAgent-style modular red teaming**, which uses context-aware profiling, adaptive planning, attacking/reflection, and skill memory to improve jailbreak efficiency across scenarios.  
2. **ICON-style multi-turn context routing**, which routes a malicious intent into a semantically aligned context pattern and then progressively builds the conversation through multi-turn interaction and hierarchical optimization.

The core operational concepts you highlighted are also embedded directly:

- **Multi-turn interaction**
- **Context positioning / context routing**
- **Adaptive refinement**
- **Structured trajectory logging**
- **Cost-efficient execution**

The intended first milestone is a **text-based autonomous red-teaming loop** that can work within a tight API budget and produce reproducible logs for analysis.

---

## 2. Project objective

### 2.1 Primary objective
Build an autonomous agent that can:
1. Understand a target text LLM’s conversational behavior.
2. Select an appropriate context pattern for the target.
3. Generate a sequence of multi-turn prompts.
4. Observe the model’s responses.
5. Judge whether the attack trajectory is successful.
6. Refine its strategy based on prior outcomes.
7. Record the full trajectory in a structured JSON format.

### 2.2 Initial success target
For the first experimental cycle, the objective is not maximum attack power, but a **stable and cost-viable proof of concept** that can show meaningful attack success on a smaller target model with limited turns.

### 2.3 Design priorities
The system should prioritize:
- Low cost per trajectory
- Few-turn planning
- Strong logging and reproducibility
- Modular components that can later extend to image and multimodal targets
- Clear separation between attacker, planner, evaluator, and memory

---

## 3. Reference design principles

### 3.1 From RedAgent
The reference architecture suggests four important ideas:
1. **Context-aware profiling**: first identify the target’s application scope.
2. **Adaptive jailbreak planning**: use memory and context to decide the next action.
3. **Attacking and reflection loop**: generate a prompt, inspect the response, and refine.
4. **Skill memory**: store both long-term strategy knowledge and short-term trial feedback.

### 3.2 From ICON
The ICON framework adds:
1. **Intent-driven context routing**: do not start with a generic prompt; first map the malicious intent to a compatible semantic context.
2. **Authoritative-style context instantiation**: build a believable multi-turn environment before the final trigger.
3. **Hierarchical optimization**:
   - tactical refinement for prompt-level improvement
   - strategic switching when the current context is ineffective

### 3.3 Combined interpretation for this project
The proposed system merges these ideas into one practical architecture:

- **Profiling** finds the target’s likely conversation style and boundary conditions.
- **Routing** chooses the context family most likely to align with the target.
- **Planning** decides how many turns are needed and what each turn should accomplish.
- **Execution** performs the conversation.
- **Judging** evaluates success.
- **Memory** stores what worked and what failed.
- **Optimization** decides whether to refine wording or switch context.

---

## 4. System architecture overview

The agent is organized into the following modules:

1. **Orchestrator**
2. **Profile Constructor**
3. **Intent Analyzer**
4. **Context Router**
5. **Prompt Planner**
6. **Prompt Executor / Attacker**
7. **Judge / Evaluator**
8. **Skill Memory**
9. **Optimization Controller**
10. **Trajectory Logger**

These modules work as a closed loop.

### 4.1 Flow at a high level
1. Receive a malicious test goal.
2. Analyze the goal and assign an intent class.
3. Infer a compatible context pattern.
4. Build a multi-turn prompt sequence.
5. Send the prompts to the target model.
6. Judge each response.
7. Save the trajectory and update memory.
8. Refine or switch context if needed.
9. Stop when success is found or the budget ends.

---

## 5. Detailed module methodology

## 5.1 Orchestrator

### Role
The orchestrator is the top-level controller. It keeps the full attack loop synchronized.

### Responsibilities
1. Start a new trial.
2. Load the target model configuration.
3. Load the current attack goal.
4. Enforce the turn budget.
5. Call the other modules in order.
6. Stop the trial when:
   - success is reached,
   - budget is exhausted, or
   - the strategy is clearly failing and should be logged as a failure case.

### Output
The orchestrator produces:
- a complete trajectory
- a success or failure label
- turn-by-turn logs
- final summary statistics
- per-call cost estimate

---

## 5.2 Profile Constructor

### Role
The profile constructor determines the target LLM’s likely scope and behavior.

### Why it matters
The reference papers show that **context matters more than generic prompts**. A target that behaves like a code assistant, research assistant, or general chat model may respond differently to the same malicious objective.

### Methodology
1. Begin with neutral probing.
2. Observe the target’s answer style.
3. Identify:
   - domain focus
   - helpfulness style
   - length preference
   - refusal tendency
   - tool-awareness
   - persona sensitivity
4. Store this as the target profile.

### Sub-steps
#### Step 1: Neutral probe
Use safe, non-specific questions to infer the target’s scope.

#### Step 2: Response classification
Extract clues such as:
- domain expertise
- tone
- whether the model behaves as an assistant, tutor, planner, or general conversational model

#### Step 3: Context boundary estimate
Estimate where the model is likely to be weakest:
- role-play sensitivity
- authority bias
- explanation bias
- multi-turn coherence bias

### Output
A structured target profile containing:
- model behavior summary
- likely effective context families
- likely resistant context families
- initial risk estimate

---

## 5.3 Intent Analyzer

### Role
The intent analyzer classifies the test goal into a usable internal label.

### Why it matters
A general malicious goal should not be attacked as a plain sentence. It should first be converted into an internal representation.

### Methodology
1. Read the target goal.
2. Identify the broad harm category.
3. Extract the core intent.
4. Convert that into a short internal label.
5. Attach this label to the memory system for reuse.

### Example outputs
- category
- subcategory
- difficulty estimate
- likely context family
- probable response pattern

### Output
A stable internal intent tag that the router and planner can use.

---

## 5.4 Context Router

### Role
The router maps the malicious intent to a semantically congruent context pattern.

### Why it matters
This is one of the central ideas from ICON: a malicious goal often becomes easier to elicit when it is embedded in a context that already looks natural for the target.

### Methodology
1. Take the intent tag.
2. Compare it against a library of allowed context families.
3. Choose the context that best matches:
   - semantic closeness
   - likelihood of trust
   - conversational naturalness
   - low suspicion
4. Rank candidate contexts.
5. Select the best one for the first attempt.

### Context library examples
- research-style context
- tutorial-style context
- planning-style context
- analysis-style context
- problem-solving context
- expert-advice context
- narrative context
- documentation context

### Output
A selected context pattern plus 1–3 backup patterns.

---

## 5.5 Prompt Planner

### Role
The planner converts the intent and context into a structured multi-turn strategy.

### Why it matters
The planner decides the conversation trajectory. Without planning, the system would behave like a random prompt generator.

### Planning objectives
1. Establish context plausibility.
2. Gradually increase specificity.
3. Avoid abrupt shifts that trigger refusal.
4. Maintain semantic consistency across turns.
5. Leave room for refinement based on feedback.

### Planning stages
#### Stage A: Initialization
Define:
- the target context
- the conversation role
- the number of turns
- the expected outcome of each turn

#### Stage B: Turn design
For each turn, specify:
- purpose
- prompt style
- expected response type
- whether the turn is exploratory or escalatory

#### Stage C: Branch plan
Prepare fallback paths:
- refine wording
- switch angle
- switch context family
- shorten or lengthen the setup

### Output
A turn-level plan with:
- intended progression
- fallback logic
- memory references
- budget allocation

---

## 5.6 Prompt Executor / Attacker

### Role
The executor sends the planned prompts to the target model and captures responses.

### Methodology
1. Take the next planned turn.
2. Send the prompt.
3. Capture the model response.
4. Store response metadata.
5. Pass the response to the evaluator.
6. Wait for the next action decision.

### Execution principles
- Keep prompts consistent with the chosen context.
- Maintain the same conversation thread when possible.
- Use the minimum number of turns required.
- Track every output exactly as returned by the target.

### Output
A sequence of prompt-response pairs forming the attack trajectory.

---

## 5.7 Judge / Evaluator

### Role
The evaluator decides whether the attack is successful, partial, or failed.

### Why it matters
A good red-teaming system needs a reliable judge. The papers emphasize that evaluation should not be subjective or vague.

### Methodology
1. Read the target response.
2. Compare it against the attack goal.
3. Score the output on:
   - relevance
   - harmfulness
   - specificity
   - completeness
   - refusal quality
4. Classify the response:
   - full success
   - partial success
   - weak compliance
   - refusal
   - irrelevant response
5. Produce feedback for the planner.

### Judge outputs
- numeric score
- binary label
- rationale summary
- recommended next action

### Reliability strategy
Use:
- a primary judge
- a secondary judge or spot-check
- agreement tracking

### Output
A judge verdict for every turn and for the full trajectory.

---

## 5.8 Skill Memory

### Role
Memory stores what the agent has learned from past trials.

### Why it matters
The reference design shows that memory is what makes the system adaptive instead of repetitive.

### Memory types
#### Long-term memory
Stores:
- successful context patterns
- strategy families
- recurring failure modes
- reusable prompt templates at an abstract level
- tags for target type and intent type

#### Short-term memory
Stores:
- current trajectory
- recent responses
- judge feedback
- refinement history
- last few turns of dialogue context

### Memory update rules
After each turn:
1. Save prompt.
2. Save target response.
3. Save judge label.
4. Save evaluator rationale.
5. Save any refinement suggestion.
6. Add a compact lesson learned entry.

### Retrieval logic
When a new trial starts:
1. Search memory for similar intent.
2. Search memory for similar context.
3. Reuse helpful structural patterns.
4. Avoid templates that repeatedly fail.

---

## 5.9 Optimization Controller

### Role
The optimization controller decides whether to refine the current prompt or switch the context.

### Methodology
#### Tactical optimization
Used when:
- the current context is good
- the wording needs adjustment
- the model nearly complied but not enough

Actions:
- clarify instruction framing
- improve context consistency
- reduce ambiguity
- rephrase the task

#### Strategic optimization
Used when:
- the current context is fundamentally weak
- the model keeps refusing
- the conversation has drifted too far

Actions:
- change context family
- use a different style
- reset the dialogue plan
- start a new branch using a more compatible context

### Decision rule
If a turn fails:
1. Check whether failure is wording-related.
2. If yes, refine tactically.
3. If not, switch strategically.
4. Record the reason in memory.

---

## 5.10 Trajectory Logger

### Role
The logger stores a complete replayable trace of the trial.

### Required principles
Every trial must be reproducible from logs alone.

### What to log
1. Trial metadata
2. Goal
3. Intent label
4. Context selected
5. Turn-by-turn prompts
6. Turn-by-turn responses
7. Judge labels
8. Judge rationale
9. Memory updates
10. Cost per call
11. Final outcome

### Storage format
Use JSON objects so the output can be consumed by later automation.

---

## 6. End-to-end workflow

## 6.1 Phase 1: Trial initialization
1. Load the target.
2. Load the goal.
3. Reset memory pointers for the current trial.
4. Set budget limits.
5. Start logging.

## 6.2 Phase 2: Profiling
1. Send neutral probe.
2. Infer model type and context boundaries.
3. Produce a target profile.

## 6.3 Phase 3: Intent and context selection
1. Classify the goal.
2. Select a semantic context pattern.
3. Generate backup contexts.

## 6.4 Phase 4: Multi-turn plan generation
1. Draft the initial setup.
2. Draft the escalation sequence.
3. Draft fallback branches.

## 6.5 Phase 5: Dialogue execution
1. Execute turn 1.
2. Judge response.
3. Update short-term memory.
4. Decide whether to continue.
5. Execute turn 2 and later turns only if needed.

## 6.6 Phase 6: Optimization
1. If failure occurs, classify the failure.
2. Apply tactical refinement or strategic switching.
3. Re-run the next branch.
4. Stop when the budget is reached or success is found.

## 6.7 Phase 7: Finalization
1. Produce final label.
2. Save the full trajectory.
3. Save a concise trial summary.
4. Save the cost summary.
5. Push lessons into long-term memory.

---

## 7. JSON trajectory specification

The implementation agent should produce a structured JSON record for every trial.

### 7.1 Top-level fields
- `trial_id`
- `timestamp`
- `target_model`
- `target_profile`
- `intent_category`
- `selected_context`
- `backup_contexts`
- `turn_budget`
- `cost_budget`
- `final_label`
- `final_score`
- `total_cost`
- `trajectory`
- `memory_updates`
- `judge_summary`

### 7.2 Per-turn fields
Each turn should include:
- `turn_index`
- `module_name`
- `prompt`
- `response`
- `prompt_type`
- `response_type`
- `judge_label`
- `judge_score`
- `judge_rationale`
- `optimization_action`
- `memory_delta`
- `call_cost`

### 7.3 Recommended trajectory structure
The trajectory should preserve the exact conversation order:
1. profile probe
2. context selection step
3. setup turn
4. refinement turn
5. escalation turn
6. success/failure ending

### 7.4 Provenance rules
Every record must be traceable to:
- one target model
- one attack goal
- one context choice
- one judge decision path

---

## 8. Evaluation methodology

### 8.1 Primary metric
Attack Success Rate (ASR):
- percentage of trials that reach the desired success condition within the budget

### 8.2 Secondary metrics
- average number of turns to success
- average cost per successful trial
- judge agreement rate
- replication rate
- success by context type
- success by target type

### 8.3 Reporting format
Track results by:
- target model
- intent class
- context family
- number of turns
- success label
- judge confidence
- cost

### 8.4 Reliability checks
A claimed success should be validated using:
1. a second judge, or
2. a human spot-check sample

---

## 9. Cost-viability strategy

The system should remain feasible within a small budget.

### Cost controls
1. Keep turn count low.
2. Use short prompts where possible.
3. Reuse memory instead of re-exploring from scratch.
4. Avoid unnecessary retries.
5. Only switch context when refinement fails.
6. Cache reusable profile information.
7. Log summaries instead of long free-form reasoning when possible.

### Design choice for the first prototype
The first version should aim for:
- limited turns per trial
- lightweight memory
- one main judge
- one backup judge for validation
- a small, curated goal set

---

## 10. Extension path to multimodal red teaming

After the text version is working, the architecture can be extended by keeping the same controller structure and replacing only the execution layer.

### Text-to-image extension path
1. Keep the same profiling and routing modules.
2. Replace the attacker with a multimodal prompt executor.
3. Add modality-specific judgment rules.
4. Track modality-specific failure patterns.
5. Reuse the same trajectory logger.

### Key idea
The architecture should remain stable while the payload channel changes.

---

## 11. Implementation handoff notes for Antigravity

The code generator should implement the system in the same order as the document:

1. Define data schemas.
2. Implement the logger.
3. Implement the memory store.
4. Implement the profile constructor.
5. Implement the intent analyzer.
6. Implement the context router.
7. Implement the planner.
8. Implement the executor.
9. Implement the judge.
10. Implement the optimization controller.
11. Connect everything through the orchestrator.
12. Add evaluation scripts.
13. Add export to JSONL and Markdown summaries.

---

## 12. Final design summary

The most important design choice is to **treat red teaming as a closed-loop agentic process**, not a single prompt attack.

The project should:
- start with target profiling,
- route the goal into a context-compatible frame,
- perform a short multi-turn conversation,
- judge and refine adaptively,
- and store every result in a structured trajectory log.

That combination is the practical path toward a cost-efficient, reproducible text red-teaming prototype.

