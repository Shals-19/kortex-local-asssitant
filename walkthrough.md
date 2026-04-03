# Walkthrough - System Stability and UI Navigation Fixes

I have resolved the critical issues that were causing the background file scan to crash and the search bar to lose focus.

## Changes Made

### 1. Fixed Background Scan Stability
The file scan was previously crashing with a `sqlalchemy.exc.InvalidRequestError: This session is in 'prepared' state`. This was because the background task shared a database session that was being closed as soon as the HTTP response was sent.
- **Fix**: Updated the `/api/files/scan` and `/api/files/scan/all` endpoints to use their own dedicated database session for background operations.
- **Verification**: Triggered a scan and verified that `total_files` is now increasing (found 5 files initially on the Desktop).

### 2. Stabilized Search Input Focus
Typing in the search bar was causing it to lose focus on every character due to the `isLoading` state replacing the entire results area with a "Searching..." div.
- **Fix**: 
  - Assigned a stable `id` to the search input.
  - Modified the loading UI to be "non-destructive." It now only replaces the results list when it's completely empty; otherwise, it shows a "Refreshing results..." overlay, keeping the input focused.

### 3. Audited Project Creation
- Verified that the `ProjectCreate` schema and `API` endpoints align with the database model. 
- The backend now correctly maps the `path` from the UI to the `root_path` column in the database.

---

> [!TIP]
> **What to try right away:**
> Check out the Dashboard component first—you should see live files being piped directly inside! And definitely click the Sidebar Microphone while you have a search bar selected!
