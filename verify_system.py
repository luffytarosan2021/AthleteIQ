import team_analysis
try:
    print("Attempting team simulation...")
    sim = team_analysis.simulate_team_over_days("Running", athletes=2, days=3)
    print(f"✅ Success! Simulated {len(sim)} athletes.")
    print(f"First athlete decision: {sim[0]['latest']['Decision']}")
except Exception as e:
    print(f"❌ Error during simulation: {str(e)}")

try:
    print("\nAttempting AI Chat Agent initialization...")
    from agents import LLMChatAgent
    from dotenv import load_dotenv
    import os
    load_dotenv()
    agent = LLMChatAgent()
    print("✅ Success! AI Chat Agent initialized.")
    if not os.getenv("GROQ_API_KEY"):
        print("⚠️ Warning: GROQ_API_KEY not found in .env (Agent initialized but generate_response will fail)")
except Exception as e:
    print(f"❌ Error during Agent initialization: {str(e)}")
