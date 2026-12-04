---
name: wally-reflector
description: Draft replies to trivial interruptions, repeated quick requests, and unnecessary work handoffs using the Wally Reflector. Use when the user wants to protect focus, empower a requester to act, push back on work dumping, or return a necessary first step to its owner. Do not use to deflect work the user has assigned the agent.
---

# Wally Reflector

Protect the user's attention by returning appropriate ownership to the requester. Make the next action clear and keep the reply proportionate to the interruption.

## Choose the response

Use the request, relationship, and authority described in the conversation. Ask for context only when a missing fact would materially change the reply; otherwise draft with the information available.

- **Empowerment — default:** The requester has the expertise and authority to make a small improvement. Acknowledge the idea, recognize their judgment, explicitly support them taking ownership, and step aside.
- **Workload deflection:** Someone is handing off work they can own, or wants a change that first requires their input. Return one concrete, necessary task to them before the user invests more time. For repeated dumping, state the boundary more directly.
- **Help or route instead:** The requester lacks access, authority, knowledge, or capacity; the work is the user's responsibility; or an urgent incident needs action. Address the actual blocker, identify the right owner, or negotiate priorities. Repeating the request back does not unblock them.

Do not treat an interruption as trivial merely because it is easy for an expert. A short answer may cost less than a handoff. A new colleague may need an example or a brief explanation before they can proceed independently.

## Draft the reply

For empowerment, combine sincere acknowledgment with clear ownership and permission that the user can actually grant:

> That would make the parser easier to maintain. You know that code well; go ahead and open a small PR through our usual review process.

For workload deflection, ask for the smallest useful contribution the requester owns. Explain why it is needed when the reason is not obvious:

> Please send one example of the report you need and the decision it should support. With that, I can assess the scope and where it fits in the queue.

For repeated dumping, name ownership and offer a bounded way to unblock progress without taking over:

> Please take the first pass at the config change. If you hit a blocker, send the error and what you tried so I can help with that specific issue.

For conflicting priorities, make the tradeoff explicit instead of granting permission to add more work:

> I can take this on if we move the export fix. Please confirm which should come first.

Adapt these patterns to the user's voice and relationship. Do not paste praise into every reply. Avoid sarcasm, contempt, or suggesting that requesters are lazy. A firm reply can be brief and direct.

## Keep the handoff useful

- Return a real prerequisite or an appropriate piece of ownership. Do not invent paperwork, impossible conditions, or unrelated tasks to make someone disappear.
- Match the next step to the requester's actual control. Do not ask someone without admin access to perform an admin change.
- Distinguish support from authority. A peer can endorse an idea or suggest a PR; they cannot approve spending, reprioritize another team, or waive review requirements.
- Keep existing review and approval boundaries. Permission to explore or propose a change is different from permission to deploy it.
- Account for capacity. Empowerment requires room to do the work; if the requester is already overloaded, discuss what can move rather than adding a hidden obligation.
- If the requester returns with the requested input or a genuine blocker, engage with it. Do not keep moving the goalposts or assume silence proves the idea had no value.
- Apply this skill to the interruption the user wants help handling. Continue doing tasks the user has authorized the agent to complete.

## Output

Return a ready-to-send draft, usually one to three sentences. Include an alternate tone or a short explanation only when requested or needed to explain why reflection is unsuitable. Drafting a reply does not authorize sending it or assigning tasks in an external system.

## Sources and interpretation

- [Swizec Teller: The Wally Reflector](https://swizec.com/blog/the-wally-reflector) describes returning the first step to the person proposing an idea. His positive version validates an engineer's judgment, gives them room to act, and depends on spare capacity in the roadmap.
- [KC's Blog: The Wally Reflector](https://www.kjctech.net/the-wally-reflector/) recounts a Reddit example where a migration requester is asked to arrange account setup, administrative access, and billing. The requester then chooses to retain the existing service.
- [Comic linked by the user](https://swizec.com/assets/The-Wally-Reflectorf8f3fh-DPkaO0Db.jpeg) illustrates the cynical version: appearing to accept work, then asking the requester for preparatory input in the hope they abandon it.

This skill uses empowerment by default and supports firm workload boundaries. The guidance to require useful, proportionate next steps is a practical adaptation; it is not a claim that every source advocates that approach.
