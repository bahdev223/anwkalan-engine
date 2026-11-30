# Assessment engine — extracted implementation

The existing Python assessment core is separated from Django. It distinguishes response mode, evaluation mode, evidence type and mastery evidence policy. A camera/photo is an input channel, not an independent grading method.

- Assessment policy selects an existing validated activity based on pedagogical needs and device capabilities; it does not invent an assessment.
- Deterministic evaluators handle counting/association and provide misconception codes and detailed evidence.
- Mathematical equivalence uses bounded polynomial and exact rational/radical arithmetic. Unsupported expressions must not be treated as verified equivalences.
- The rubric engine converts approved criterion levels into weighted scores; a model is not authorized to assign arbitrary points. Human review and confidence policies remain relevant.

The library accepts lightweight objects matching the existing input protocol. Database access, AI/vision transcription, authorization, official mastery persistence and service adapters remain outside this core. No public endpoint accepting untrusted submissions is introduced here. These are existing algorithms, not evidence of scientific effectiveness.

Source revision: `d9778aa2090621c48de2fb2cea6c844602c1b71a`. See [provenance](assessment-provenance.json). Only imports were relocated. Original regression tests are migrated separately; production integration and licensing review remain pending.
