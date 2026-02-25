"""
Main agent for analyzing meeting transcripts and producing structured JSON output.
Now uses Groq API by default (FREE - No credit card needed).
"""
import json
import os
import re
import sys
from typing import Dict, Optional
from dotenv import load_dotenv

# Try to import Groq (default), fallback to OpenAI if needed
try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    try:
        from openai import OpenAI
        OPENAI_AVAILABLE = True
    except ImportError:
        OPENAI_AVAILABLE = False

from utils import (
    load_people_directory,
    match_name,
    resolve_deadline,
    determine_priority,
    validate_json_output
)
from prompts import get_analysis_prompt

# Load environment variables
load_dotenv()


class MeetingTranscriptAnalyzer:
    """Analyzes meeting transcripts and produces structured JSON output."""
    
    def __init__(self, api_key: Optional[str] = None, provider: Optional[str] = None):
        """
        Initialize the analyzer with Groq API key (default) or OpenAI.
        
        Args:
            api_key: API key for the provider (default: from GROQ_API_KEY or OPENAI_API_KEY env var)
            provider: 'groq' (default) or 'openai'
        """
        self.provider = provider or os.getenv('PROVIDER', 'groq').lower()
        
        if self.provider == 'groq':
            if not GROQ_AVAILABLE:
                raise ImportError("Groq package not installed. Run: pip install groq")
            api_key = api_key or os.getenv('GROQ_API_KEY')
            if not api_key:
                raise ValueError("Groq API key is required. Set GROQ_API_KEY environment variable or pass it to the constructor.")
            self.client = Groq(api_key=api_key)
            self.model = os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')
        elif self.provider == 'openai':
            if not OPENAI_AVAILABLE:
                raise ImportError("OpenAI package not installed. Run: pip install openai")
            api_key = api_key or os.getenv('OPENAI_API_KEY')
            if not api_key:
                raise ValueError("OpenAI API key is required. Set OPENAI_API_KEY environment variable or pass it to the constructor.")
            self.client = OpenAI(api_key=api_key)
            self.model = os.getenv('OPENAI_MODEL', 'gpt-4-turbo-preview')
        else:
            raise ValueError(f"Unknown provider: {self.provider}. Choose 'groq' or 'openai'.")
    
    def analyze(
        self,
        transcript: str,
        people_dir_path: str,
        reference_date: str
    ) -> Dict:
        """
        Analyze a meeting transcript and produce structured JSON output.
        
        Args:
            transcript: The meeting transcript text
            people_dir_path: Path to the people directory JSON file
            reference_date: Reference date for resolving relative deadlines (YYYY-MM-DD)
        
        Returns:
            Dictionary with keys: action_items, key_decisions, risks_questions, 
            follow_up_emails, summary
        """
        # Load people directory with error handling
        try:
            people_dir = load_people_directory(people_dir_path)
        except Exception as e:
            print(f"Warning: Failed to load people directory: {e}", file=sys.stderr)
            people_dir = {}  # Use empty dict if loading fails
        
        # Generate the prompt
        try:
            prompt = get_analysis_prompt(transcript, people_dir, reference_date)
        except Exception as e:
            raise ValueError(f"Failed to generate analysis prompt: {str(e)}")
        
        # Call API (Groq or OpenAI) with retry logic
        max_retries = 3
        retry_count = 0
        content = None
        result = None
        
        while retry_count < max_retries:
            try:
                # Truncate very long transcripts to avoid token limits
                # Most models have ~32k-128k token limits, so we'll keep it reasonable
                max_transcript_length = 50000  # characters, roughly 12k tokens
                if len(transcript) > max_transcript_length:
                    # Keep the beginning and end, truncate middle
                    truncated = transcript[:max_transcript_length//2] + "\n\n[... transcript truncated for length ...]\n\n" + transcript[-max_transcript_length//2:]
                    # Update prompt with truncated transcript
                    prompt = get_analysis_prompt(truncated, people_dir, reference_date)
                
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an expert meeting transcript analyzer. You extract structured information from meetings and output ONLY valid JSON without markdown code blocks or explanatory text. Always return valid JSON with keys: action_items, key_decisions, risks_questions, follow_up_emails, summary."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    temperature=0.3,
                    response_format={"type": "json_object"}
                )
                
                # Extract JSON from response
                if not response or not response.choices or len(response.choices) == 0:
                    raise ValueError("Empty response from API")
                
                content = response.choices[0].message.content.strip()
                
                if not content:
                    raise ValueError("Empty content in API response")
                
                # Remove markdown code blocks if present
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                content = content.strip()
                
                # Try to parse JSON
                try:
                    result = json.loads(content)
                except json.JSONDecodeError as json_err:
                    # Try to extract JSON from malformed response
                    # Look for JSON object in the content
                    json_match = re.search(r'\{.*\}', content, re.DOTALL)
                    if json_match:
                        try:
                            result = json.loads(json_match.group(0))
                        except:
                            if retry_count < max_retries - 1:
                                retry_count += 1
                                continue
                            raise ValueError(f"Failed to parse JSON response: {json_err}. Response preview: {content[:200]}")
                    else:
                        if retry_count < max_retries - 1:
                            retry_count += 1
                            continue
                        raise ValueError(f"Failed to parse JSON response: {json_err}. Response preview: {content[:200]}")
                
                # Successfully parsed, break out of retry loop
                break
                
            except json.JSONDecodeError as e:
                if retry_count < max_retries - 1:
                    retry_count += 1
                    continue
                print(f"Error parsing JSON response: {e}", file=sys.stderr)
                print(f"Response content: {content[:500] if content else 'No content'}", file=sys.stderr)
                raise ValueError(f"Failed to parse JSON response from {self.provider} after {max_retries} attempts: {e}")
            except Exception as e:
                error_msg = str(e)
                # Check if it's a retryable error
                retryable_errors = ['rate limit', '429', 'timeout', 'connection', '500', '503', '502']
                if any(err in error_msg.lower() for err in retryable_errors) and retry_count < max_retries - 1:
                    retry_count += 1
                    import time
                    time.sleep(2 ** retry_count)  # Exponential backoff
                    continue
                print(f"Error calling {self.provider.upper()} API: {e}", file=sys.stderr)
                raise
        
        if result is None:
            raise ValueError(f"Failed to get valid response from {self.provider} after {max_retries} attempts")
        
        # Validate output structure first
        result = validate_json_output(result)
        
        # Post-process: match names, resolve deadlines, set priorities
        try:
            result = self._post_process(result, people_dir, reference_date, transcript)
        except Exception as e:
            # If post-processing fails, log but don't fail - return validated result
            print(f"Warning: Post-processing failed: {e}", file=sys.stderr)
            # Result is already validated, so we can return it
        
        # Final validation
        result = validate_json_output(result)
        
        return result
    
    def _post_process(
        self,
        result: Dict,
        people_dir: Dict[str, Dict[str, str]],
        reference_date: str,
        transcript: str
    ) -> Dict:
        """
        Post-process the LLM output to:
        - Match names correctly
        - Resolve deadlines
        - Ensure priorities are set correctly
        - Validate email addresses
        """
        # Post-process action items - with error handling
        if 'action_items' in result and isinstance(result['action_items'], list):
            for item in result['action_items']:
                if not isinstance(item, dict):
                    continue
                try:
                    # Match owner name to people directory
                    if 'owner' in item and item['owner']:
                        owner = item['owner']
                        matched_name = match_name(owner, people_dir)
                        if matched_name:
                            item['owner'] = matched_name
                        # If not matched, try to keep the original or mark as unclear
                    
                    # Resolve deadline if not already resolved
                    if 'deadline' in item:
                        deadline = item['deadline']
                        if deadline and isinstance(deadline, str):
                            # Check if it's already in YYYY-MM-DD format
                            if not re.match(r'^\d{4}-\d{2}-\d{2}$', deadline):
                                resolved = resolve_deadline(deadline, reference_date)
                                if resolved:
                                    item['deadline'] = resolved
                                elif deadline.lower() in ['null', 'none', 'unknown', 'unclear']:
                                    item['deadline'] = None
                        elif deadline is None or deadline == "":
                            # Try to infer from evidence
                            evidence = item.get('evidence', '')
                            if evidence:
                                resolved = resolve_deadline(evidence, reference_date)
                                if resolved:
                                    item['deadline'] = resolved
                    
                    # Ensure priority is set
                    if 'priority' not in item or not item['priority']:
                        evidence = item.get('evidence', '')
                        if evidence:
                            item['priority'] = determine_priority(evidence)
                        else:
                            item['priority'] = 'Medium'
                    elif item['priority'] not in ['High', 'Medium', 'Low']:
                        # Normalize priority
                        evidence = item.get('evidence', '')
                        item['priority'] = determine_priority(evidence) if evidence else 'Medium'
                except Exception as e:
                    # If processing one item fails, continue with others
                    print(f"Warning: Failed to process action item: {e}", file=sys.stderr)
                    continue
        
        # Post-process follow-up emails to match action items
        if 'follow_up_emails' in result and isinstance(result['follow_up_emails'], list):
            action_items = result.get('action_items', [])
            
            # Ensure we have an email for each action item
            if len(result['follow_up_emails']) != len(action_items):
                # Rebuild email list
                new_emails = []
                for item in action_items:
                    if not isinstance(item, dict):
                        continue
                    try:
                        owner = item.get('owner', '')
                        owner_email = None
                        
                        if owner in people_dir:
                            owner_email = people_dir[owner]['email']
                        else:
                            # Try to find email for owner
                            matched_name = match_name(owner, people_dir)
                            if matched_name and matched_name in people_dir:
                                owner_email = people_dir[matched_name]['email']
                        
                        if owner_email:
                            task = item.get('task', '')
                            deadline = item.get('deadline', None)
                            
                            subject = f"Follow-up: {task[:50]}" if task else "Action Item Follow-up"
                            if deadline:
                                subject += f" (Due: {deadline})"
                            
                            body = f"""Hi {owner},

This is a follow-up from our recent meeting regarding the following action item:

Task: {task}
"""

                            if deadline:
                                body += f"Deadline: {deadline}\n"
                            else:
                                body += "Deadline: To be confirmed\n"
                            
                            if 'priority' in item:
                                body += f"Priority: {item['priority']}\n"
                            
                            body += f"""
Evidence from meeting: "{item.get('evidence', 'N/A')}"

Please confirm that you will complete this task by the deadline. If you have any questions or concerns, please let me know.

Best regards,
Meeting Notes System
"""
                            
                            new_emails.append({
                                'to': owner_email,
                                'subject': subject,
                                'body': body
                            })
                    except Exception as e:
                        # If processing one email fails, continue with others
                        print(f"Warning: Failed to process email for action item: {e}", file=sys.stderr)
                        continue
                
                result['follow_up_emails'] = new_emails
            else:
                # Validate existing emails have correct addresses
                for i, email in enumerate(result['follow_up_emails']):
                    if not isinstance(email, dict):
                        continue
                    if i < len(action_items):
                        item = action_items[i]
                        if not isinstance(item, dict):
                            continue
                        try:
                            owner = item.get('owner', '')
                            
                            # Verify email matches owner
                            if owner in people_dir:
                                correct_email = people_dir[owner]['email']
                                if email.get('to') != correct_email:
                                    email['to'] = correct_email
                        except Exception as e:
                            print(f"Warning: Failed to validate email {i}: {e}", file=sys.stderr)
                            continue
        
        return result


def main():
    """Main entry point for command-line usage."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Analyze meeting transcripts and produce structured JSON output.'
    )
    parser.add_argument(
        'transcript_file',
        type=str,
        help='Path to the meeting transcript file'
    )
    parser.add_argument(
        '--people',
        type=str,
        default='people.json',
        help='Path to the people directory JSON file (default: people.json)'
    )
    parser.add_argument(
        '--reference-date',
        type=str,
        required=True,
        help='Reference date for resolving relative deadlines (YYYY-MM-DD)'
    )
    parser.add_argument(
        '--output',
        type=str,
        help='Output file path (default: stdout)'
    )
    parser.add_argument(
        '--api-key',
        type=str,
        help='API key for the provider (default: from GROQ_API_KEY or OPENAI_API_KEY env var)'
    )
    parser.add_argument(
        '--provider',
        type=str,
        choices=['groq', 'openai'],
        default='groq',
        help='AI provider to use: groq (default, FREE) or openai'
    )
    
    args = parser.parse_args()
    
    # Read transcript
    try:
        with open(args.transcript_file, 'r', encoding='utf-8') as f:
            transcript = f.read()
    except FileNotFoundError:
        print(f"Error: Transcript file not found: {args.transcript_file}", file=sys.stderr)
        sys.exit(1)
    
    # Resolve people directory path
    people_dir_path = args.people
    if not os.path.isabs(people_dir_path):
        # If relative, try in same directory as transcript or current directory
        transcript_dir = os.path.dirname(args.transcript_file)
        if transcript_dir:
            candidate_path = os.path.join(transcript_dir, people_dir_path)
            if os.path.exists(candidate_path):
                people_dir_path = candidate_path
        if not os.path.exists(people_dir_path):
            # Try in data directory
            data_dir = os.path.join(os.path.dirname(__file__))
            candidate_path = os.path.join(data_dir, people_dir_path)
            if os.path.exists(candidate_path):
                people_dir_path = candidate_path
    
    # Analyze transcript
    try:
        analyzer = MeetingTranscriptAnalyzer(api_key=args.api_key, provider=args.provider)
        result = analyzer.analyze(transcript, people_dir_path, args.reference_date)
    except Exception as e:
        print(f"Error analyzing transcript: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Output result
    output_json = json.dumps(result, indent=2, ensure_ascii=False)
    
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(output_json)
    else:
        print(output_json)


if __name__ == '__main__':
    main()
