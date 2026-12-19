# Intent Moments

Prototype for the Media.net APM case (Topic 4: contextual targeting in the ad server).

Intent Moments reads three privacy-safe signals on every page load (what the page is about, how the reader arrived, and what they read earlier in this visit) and turns them into one 0 to 100 intent score that advertisers can bid on. No cookies, no personal data.

## Run locally

    pip install -r requirements.txt
    streamlit run app.py

## Optional AI page reader

Add `OPENAI_API_KEY` or `TOGETHER_API_KEY` in Streamlit Secrets. Without a key, pasted articles are read by the built-in keyword reader and the whole demo still works.

Articles, ads, CPMs and traffic are simulated. The scoring, referral parsing, session logic and auction rules are real code.
