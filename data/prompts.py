"""
Prompts for meeting transcript analysis.
"""
from typing import List, Dict


def get_analysis_prompt(transcript: str, people_dir: Dict[str, Dict[str, str]], 
                       reference_date: str) -> str:
    """
    Generate the main prompt for analyzing the meeting transcript.
    Handles very long transcripts by truncating if necessary.
    """
    # Limit transcript length to avoid token limits (keep it reasonable)
    max_transcript_length = 50000  # characters
    if len(transcript) > max_transcript_length:
        # Keep beginning and end, truncate middle
        half = max_transcript_length // 2
        transcript = transcript[:half] + "\n\n[... transcript truncated for length ...]\n\n" + transcript[-half:]
    
    people_list = "\n".join([
        f"- {name}: {info.get('role', 'Unknown')} ({info.get('email', 'N/A')})"
        for name, info in people_dir.items()
    ])
    
    if not people_list:
        people_list = "No people directory available."
    
    prompt = f"""You are an expert AI assistant specializing in analyzing meeting transcripts and extracting structured information.

**People Directory:**
{people_list}

**Reference Date:** {reference_date}
(Use this date to resolve relative deadlines like "by Friday", "next week", "end of week", etc.)

**Meeting Transcript:**
```
{transcript}
```

Your task is to analyze this transcript and produce a structured JSON output with the following sections:

1. **action_items** - A list of actionable items discussed in the meeting. Each item should have:
   - "task": A clear, specific description of what needs to be done
   - "owner": The full name of the responsible person (MUST match exactly a name from the People Directory above)
   - "deadline": The date in YYYY-MM-DD format, resolved using the reference date. If unclear, use null or infer a reasonable deadline
   - "priority": One of "High", "Medium", or "Low" based on urgency language (e.g., "ASAP", "by Friday", "end of week" → High/Medium)
   - "evidence": An exact excerpt or phrase from the transcript that justifies this action item

2. **key_decisions** - A list of major decisions that were agreed upon in the meeting. Each decision should be a clear, concise statement.

3. **risks_questions** - A list of identified risks, open questions, or unclear points raised during the meeting.

4. **follow_up_emails** - A list of email drafts for each action item. Each email should have:
   - "to": The email address from the People Directory for the action item owner
   - "subject": A concise, professional subject line
   - "body": A professional follow-up email asking the owner to confirm or complete the task, including relevant context and deadline

5. **summary** - A short human-readable summary (2-4 sentences) covering:
   - What was discussed
   - Main outcomes
   - Next steps

**Important Rules:**
- When matching names from the transcript (which may use first names) to the People Directory, use the full name format
- If a person mentioned isn't in the directory, do your best to infer from context or mark as unclear
- Resolve all relative deadlines using the reference date ({reference_date})
- Prioritize items based on urgency language: "ASAP", "urgent", "immediately" → High; specific deadlines like "by Friday" → Medium; general tasks → Low
- Include exact transcript excerpts as evidence for action items
- Generate professional, courteous follow-up emails
- Return ONLY valid JSON - no markdown code blocks, no explanatory text

Return the output as a JSON object with these exact top-level keys:
- action_items
- key_decisions
- risks_questions
- follow_up_emails
- summary
"""
    
    return prompt
