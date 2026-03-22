# Preflight Check

Before each run:

- confirm the topic is not paused or terminated
- confirm the model and approved token cap
- read the current remaining budget from the approved budget source
- confirm notebook binding exists and notebook access works
- confirm no other run is active for the same topic

If any check fails, transition to `blocked`.
