# Meeting Transcript Analyzer

An AI-powered web application for analyzing meeting transcripts and extracting structured information including action items, key decisions, risks, and follow-up emails.

## Features

- **Web Interface**: Beautiful, modern UI with drag-and-drop file upload
- **Multiple File Support**: Upload and analyze multiple transcripts simultaneously
- **Action Items Extraction**: Identifies tasks with owners, deadlines, and priorities
- **Key Decisions**: Captures important decisions made during meetings
- **Risks & Questions**: Flags potential issues and open questions
- **Follow-up Emails**: Generates professional email drafts for each action item
- **Meeting Summary**: Produces comprehensive overview of the meeting
- **Transcript Display**: View uploaded transcripts alongside analysis results

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up your Groq API key (FREE - No credit card required):
   - Get your free API key from: https://console.groq.com/keys
   - Create a `.env` file in the `data` directory:
```
GROQ_API_KEY=your-groq-api-key-here
PROVIDER=groq
```

Or set as environment variable:
```bash
export GROQ_API_KEY="your-groq-api-key-here"
export PROVIDER="groq"
```

## Usage

### Web Interface (Recommended)

1. Start the Flask server:
```bash
cd data
python app.py
```

2. Open your browser and navigate to:
```
http://localhost:5000
```

3. Upload one or more transcript files (.txt)
4. Select a reference date
5. Click "Analyze Transcript(s)"
6. View results with tabs for Transcript, Action Items, Decisions, Risks, Emails, and Summary
7. Download JSON results for each file

### Command Line

```bash
python agent.py <transcript_file> --reference-date YYYY-MM-DD [OPTIONS]
```

**Example:**
```bash
python agent.py transcripts/sprint_planning.txt --reference-date 2026-01-10 --people people.json --output output/result.json
```

**Arguments:**
- `transcript_file`: Path to the meeting transcript file (required)
- `--reference-date`: Reference date for resolving relative deadlines in YYYY-MM-DD format (required)
- `--people`: Path to the people directory JSON file (default: `people.json`)
- `--output`: Output file path (default: prints to stdout)
- `--provider`: AI provider to use: `groq` (default, FREE) or `openai`
- `--api-key`: API key for the provider (default: from environment variables)

### Python API

```python
from agent import MeetingTranscriptAnalyzer

# Initialize analyzer with Groq (default, FREE)
analyzer = MeetingTranscriptAnalyzer(provider='groq')

# Read transcript
with open("transcripts/sprint_planning.txt", "r") as f:
    transcript = f.read()

# Analyze
result = analyzer.analyze(
    transcript=transcript,
    people_dir_path="people.json",
    reference_date="2026-01-10"
)

# Output JSON
import json
print(json.dumps(result, indent=2))
```

## Input Format

### Meeting Transcript

The transcript should be timestamped with speaker names:
```
[00:00] James: Sprint planning kickoff. Main goal is onboarding improvements.
[00:45] Michael: This sprint is tight, so let's be realistic with scope.
[01:10] Emily: Design-wise, the biggest gap is unclear copy on the signup screen.
```

### People Directory JSON

The people directory should be a JSON file mapping full names to contact information:
```json
{
  "James Miller": {
    "email": "james.miller@example.com",
    "role": "Product Manager"
  },
  "Emily Carter": {
    "email": "emily.carter@example.com",
    "role": "Product Designer"
  }
}
```

## Output Format

The system produces a JSON object with the following structure:

```json
{
  "action_items": [
    {
      "task": "Deliver first draft copy for signup screen",
      "owner": "Emily Carter",
      "deadline": "2026-01-17",
      "priority": "Medium",
      "evidence": "[02:15] Emily: I can deliver first draft copy by Friday."
    }
  ],
  "key_decisions": [
    "Decision: we will remove the legacy signup flow this sprint."
  ],
  "risks_questions": [
    "Risk: too many dependencies might delay demo."
  ],
  "follow_up_emails": [
    {
      "to": "emily.carter@example.com",
      "subject": "Follow-up: Deliver first draft copy for signup screen (Due: 2026-01-17)",
      "body": "Hi Emily Carter,\n\nThis is a follow-up from our recent meeting..."
    }
  ],
  "summary": "The team discussed onboarding improvements for the upcoming sprint. Main focus areas include signup screen copy, backend API changes, and removing the legacy signup flow. Key action items assigned with deadlines for next week."
}
```

## Features Details

### Action Items
- **Task**: Clear, actionable description
- **Owner**: Matched from people directory (handles first name → full name matching)
- **Deadline**: Resolved from relative dates (e.g., "by Friday" → actual date)
- **Priority**: Auto-determined from urgency language ("ASAP" → High, "by Friday" → Medium, etc.)
- **Evidence**: Exact transcript excerpt justifying the item

### Key Decisions
Major decisions agreed upon during the meeting.

### Risks & Questions
Identified risks, open questions, or unclear points requiring attention.

### Follow-up Emails
Professional email drafts for each action item with:
- Correct recipient email from people directory
- Concise subject line
- Professional body with task details and deadline

### Summary
Brief human-readable overview of the meeting's discussion, outcomes, and next steps.

## Date Resolution

The system resolves relative deadlines using the reference date:
- "by Friday" → Next Friday from reference date
- "next week" → 7 days from reference date
- "end of week" → Friday of reference date's week
- "ASAP" → Same as reference date
- "by the 15th" → 15th of the month

## Name Matching

The system matches first names from transcripts to full names in the people directory:
- "Emily" → "Emily Carter"
- "James" → "James Miller"
- Handles partial matches and case-insensitive matching

## Web Interface Features

- **Drag & Drop Upload**: Intuitive file upload with visual feedback
- **Multiple File Processing**: Analyze multiple transcripts in one go
- **Real-time Results**: View analysis results immediately after processing
- **Interactive Tabs**: Switch between Transcript, Action Items, Decisions, Risks, Emails, and Summary
- **Download Results**: Download JSON results for each analyzed file
- **Error Handling**: Clear error messages for troubleshooting
- **Responsive Design**: Works on desktop, tablet, and mobile devices

## Requirements

- Python 3.8+
- Groq API key (FREE - Get from https://console.groq.com/keys)
- See `requirements.txt` for Python dependencies

## Technology Stack

- **Backend**: Flask (Python web framework)
- **AI Provider**: Groq (FREE, fast inference)
- **Frontend**: HTML5, CSS3, JavaScript (Vanilla)
- **Styling**: Modern CSS with gradients and animations
