# State Machine

Primary transitions:

- `draft -> configured`
- `configured -> ready`
- `ready -> running`
- `running -> completed`
- `running -> blocked`
- `running -> stopped_current_run`
- `running -> paused`
- `running -> terminated`
- `completed -> reporting`

Resume path:

- `paused -> ready`
- `stopped_current_run -> ready`

Terminal path:

- `terminated` remains frozen unless the user explicitly creates a new topic.
