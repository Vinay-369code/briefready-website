# BriefReady — production-focused MVP

**Evidence Before Assumptions.** A Streamlit application that turns an incomplete client request into an evidence-linked project brief.

## Included
- Request input and validation.
- Confirmed / Unclear / Missing classification.
- Evidence phrase verification: a Confirmed item without a phrase found in the original request is downgraded to Unclear.
- Vague-language detection and clarification questions.
- Editable brief plus TXT and JSON exports.
- AI provider integration through an OpenAI-compatible Chat Completions API.
- Rule-based fallback when no API key is configured or the AI service is unavailable. The interface labels this mode transparently.
- Basic automated tests and Render deployment configuration.

## Run locally
```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Enable AI analysis
Set environment variables (never commit secrets):
```bash
OPENAI_API_KEY=your_key
OPENAI_MODEL=gpt-4o-mini
OPENAI_BASE_URL=https://api.openai.com/v1
```
For local Windows PowerShell:
```powershell
$env:OPENAI_API_KEY="your_key"
$env:OPENAI_MODEL="gpt-4o-mini"
streamlit run app.py
```

Without a key, the application remains usable in rule-based fallback mode. This mode is not an LLM and should not be described as AI analysis.

## Deploy on Render
1. Push this folder to a GitHub repository.
2. In Render, choose **New → Blueprint** and connect the repository.
3. Render reads `render.yaml` and creates the service.
4. Add `OPENAI_API_KEY` in the service's Environment settings. Keep it secret.
5. Deploy and open the generated `onrender.com` URL.
6. Test the live URL with the sample request and the test checklist below.

## Test locally
```bash
pytest -q
```

## Important production notes
- No software can honestly guarantee zero bugs or passing every possible test case. Run the included tests and perform live acceptance tests before the hackathon.
- The current MVP does not include accounts, persistent project storage, collaboration, billing, or industry-specific templates; those are outside the proposal's first-version scope.
- Streamlit session state is temporary. Requests are not deliberately persisted by this app. When AI mode is enabled, request text is sent to the configured AI provider; disclose this to users.
- Add rate limiting, monitoring, a formal privacy notice, abuse controls and provider-specific data handling review before public high-volume use.
- Confirm the current AI provider's model availability and API pricing before deployment.
