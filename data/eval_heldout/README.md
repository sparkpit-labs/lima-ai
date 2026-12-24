# Held-Out Evaluation Data

This directory holds **metadata only** in the public repository. Held-out
evaluation cases and answer keys are kept private so the suite stays blind;
publishing them would let a model memorize the test instead of learning
the behavior.

What belongs here:

- Suite version and date
- Case counts by category
- SHA-256 hashes of the private suite files, so results can be tied to an
  exact suite version without revealing its contents

What never belongs here: case text, prompts, expected answers, or scoring
keys.
