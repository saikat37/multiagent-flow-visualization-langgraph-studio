from langchain.agents import create_react_agent
from langchain.tools import Tool
from langchain.agents import AgentExecutor
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
from langchain.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate
from langchain import hub
from pydantic import BaseModel, Field
import operator
import json
from typing import TypedDict, Literal
import re
from typing import TypedDict, Literal, List, Any, Optional, Annotated
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
import os
from dotenv import load_dotenv
from langchain_openai import AzureChatOpenAI
import sys
load_dotenv()




llm = AzureChatOpenAI(
            model="gpt-4o-2",
            azure_endpoint=os.getenv("AZURE_API_BASE"),
            api_key=os.getenv("AZURE_API_KEY"),
            api_version=os.getenv("AZURE_API_VERSION"),
        )




class PropertyState(TypedDict):

    user_query: str
    user_transcript: str

    agent_to_run: str
    response: str
    
    #summurization node
    summarization_transcript: str
    user_preferences: dict[str, Any]
    hidden_strategy: dict[str, Any]

    #Neighborhoods node
    recommended_neighborhoods: dict[str, Any]


    #agent node
    agent_thought: str
    agent_scratchpad: Any



def supervisor_node(state: PropertyState) -> PropertyState:
    """
    React-Style Intelligent Supervisor
    ====================================
    
    A true React-style supervisor that analyzes all states, user intent, and agent outputs
    to make intelligent decisions about the next action using structured output parsing.
    """
    
    print("React-Style Supervisor analyzing state and making decision...")
    
    # Extract all relevant state information
    user_query = state.get("user_query", "")
    user_transcript = state.get("user_transcript", "")
    agent_thought = state.get("agent_thought", "")
    agent_scratchpad = state.get("agent_scratchpad", "")
    recent_observation = state.get("recent_observation", None)
    hidden_strategies = state.get("hidden_strategies", {})
    print("🔍 COMPLETE AGENT SCRATCHPAD:")
    print(agent_scratchpad)
    print("🔍 CURRENT OBSERVATION:")
    print(recent_observation)

    # consise memory to supervisor
    import json
    
    #we initilize as new user quaries False, which means it a part of the existing quaries
    new_user_query = False

    if not agent_scratchpad or agent_scratchpad == "" or agent_scratchpad.strip() == "":
     #now we check if already there is no existing scartpad, then it is new user quaries
        new_user_query = True
    

    print(f"🔄 NEW USER QUERY STATUS: {new_user_query}")
    print(f"🔄 AGENT SCRATCHPAD: {agent_scratchpad}")
    

    
    # Create Pydantic model for structured supervisor output
    from pydantic import BaseModel, Field
    from typing import Literal
    
    class SupervisorDecision(BaseModel):
        """Structured output for supervisor decisions"""
        agent_to_run: str = Field(description="The agent to run next, or empty string for normal conversation")
        reasoning: str = Field(description="Detailed reasoning about why this agent was chosen")
        confidence: float = Field(description="Confidence level in the decision (0.0 to 1.0)")
        next_steps: str = Field(description="What should happen after the chosen agent completes")
    
    # Set up output parser
    parser = PydanticOutputParser(pydantic_object=SupervisorDecision)


    # Simple React-style analysis prompt
    analysis_prompt = f"""
    You are a React-Style Supervisor for a property search assistant.
    
    **THOUGHT**: I need to analyze the user's request and decide what action to take.
    select the most appropriate agent to run next or determine if normal conversation is sufficient.
    
    **CURRENT STATE:**
    User Query: "{user_query}"
    Agent Scratchpad: {agent_scratchpad if agent_scratchpad else "No previous executions"}
    New User Query: {new_user_query}
    
    **ANALYSIS**:
    - What is the user asking for?
    - What has been completed already (check scratchpad)?
    - What is the logical next step?
    
    **AVAILABLE AGENTS:**
    - summurization_node: summurize user transcript + [update] user prefernace (like budget, bedroom etc) + extract hidden strategies
    - neighborhood_node: Research and recommend neighborhoods
    
    **DECISION CRITERIA:**
    - If user is making changes to preferences → Run summurization_node
    - If user is asking about neighborhoods → Run neighborhood_node  
    - If user is just chatting → No agent needed (normal conversation)
    - If task is already completed → No agent needed

    u can run multiple agents one by one if user quaries contain multiple intent to be followed.
    if user mentioned anything related to neighborhood , then u need to trigger neighborhoodd at that time 

    ex: user-quaries: change my budget as 700k and then show me neighborhoods ---> then first u need to trigger summurization_node and then neighborhood_node
    
    **DECISION**: Based on my analysis, I will choose the appropriate agent or handle as normal conversation.
    
    **OUTPUT FORMAT:**
    {parser.get_format_instructions()}
    
    **IMPORTANT:**
    - agent_to_run should be one of: "summurization_node", "neighborhood_node", or "" (empty for normal conversation)
    - reasoning should explain your thought process clearly
    - confidence should be between 0.0 and 1.0
    - next_steps should describe what should happen after the chosen agent completes
    """
    
    # Get LLM decision using structured output
    result = llm.invoke(analysis_prompt)
    
    print(f" React-Style Supervisor Analysis:")
    print(result.content)
    

    
    # Parse the structured output
    try:
        parsed_decision = parser.parse(result.content)
        decision = parsed_decision.agent_to_run
        reasoning = parsed_decision.reasoning
        confidence = parsed_decision.confidence
        next_steps = parsed_decision.next_steps
        
        print(f" Supervisor Decision: {decision}")
        print(f" Reasoning: {reasoning}")
        print(f" Confidence: {confidence}")
        print(f" Next Steps: {next_steps}")
        print(f"🔄 New User Query Status: {new_user_query}")
        
    except Exception as parse_error:
        print(f" Parser error: {parse_error}")
        print(" Falling back to simple decision...")
        
        # Fallback: try to extract decision from text
        decision_match = re.search(r'"agent_to_run":\s*"([^"]*)"', result.content)
        if decision_match:
            decision = decision_match.group(1)
        else:
            decision = ""  # Default to normal conversation
        
        reasoning = "Fallback decision due to parsing error"
        confidence = 0.5
        next_steps = "Continue with normal conversation"
    

        # --- Fetch user short-term memory and preferences from state ---
    user_preferences = state.get("user_preferences", {})
    final_proeperty_recommendation = state.get("final_proeperty_recommendation", {})
    generated_conditions = state.get("generated_conditions", {})
    summurization_transcript = state.get("summarization_transcript", "")
    recommended_neighborhoods = state.get("recommended_neighborhoods", {})
    
    short_term_memory_section = f"""
        USER SHORT-TERM MEMORY:
        - Summarization Transcript: {summurization_transcript if summurization_transcript else "None"}
        - User Preferences: {user_preferences if user_preferences else "None"}
        - Hidden Strategies: {hidden_strategies if hidden_strategies else "None"}
        - Final Property Recommendation: {final_proeperty_recommendation if final_proeperty_recommendation else "None"}
        - Generated Conditions: {generated_conditions if generated_conditions else "None"}
        - Recommended Neighborhoods: {recommended_neighborhoods if recommended_neighborhoods else "None"}
        """    

    # Handle decision
    if decision == "" or decision == "normal_conversation" or decision == "end_workflow":
        print(" Normal conversation or workflow completion detected")
        
        # Generate friendly response with HTML formatting
        response_prompt = f"""
        You are a friendly real estate assistant specializing in Miami-Dade County property market updates. The user said: "{user_query}"
        
        **REASONING:** {reasoning}
      
        **while responding never assume anything. For example to response related to neighborhoods, you should not assume check in short term memory to know about what the current preferences are.**
        "Scratchpad" is for your internal reasoning and should not be shared with the user, scratchpad: {agent_scratchpad if agent_scratchpad else "No previous executions"}
        
        - you will also be given the short term memory of the user.
        - based on user quaries if user ask to show something that is already in the short term memory, then you should answer from the short term memory. But never unnneserly answer from the short term memory. just use whenever it is relevant.
        {short_term_memory_section}

        **IMPORTANT:** u you are showing some values from the short term memory, verify the values from the short term memory with the user query and the agent scratchpad. perticularly when user ask to show neighborhoods, preferances etc , then you must and should verify the values from the short term memory with the user query and the agent scratchpad.
   
        
        Be informative, engaging, and provide actionable insights. Reference any previous conversation context naturally.
        """
        
        response_result = llm.invoke(response_prompt)
        response_content = response_result.content
        
        # Parse HTML content from response
        import re
        match = re.search(r'```html\s*(.*?)\s*```', response_content, re.DOTALL)
        if match:
            html_str = match.group(1)
        else:
            html_str = response_content  # fallback if no wrapper found
        
        response = html_str
        
        return {
            "agent_to_run": "",
            "response": response,
            "agent_thought": f"Workflow completed or normal conversation. User query: {user_query}. Reasoning: {reasoning}. New user query: {new_user_query}",
            "agent_scratchpad": ""  # Clear scratchpad after workflow completion
        }
        
    elif decision in ["summurization_node", "neighborhood_node"]:
        print(f" React-Style Supervisor delegating to: {decision}")
        
        

        # Enhanced thought tracking
        new_thought = f"React-Style decision: Delegating to {decision} because: {reasoning}. User needs: {user_query}. Next steps: {next_steps}. New user query: {new_user_query}"
        # new_scratchpad = agent_scratchpad + f"\n[SUPERVISOR] React-Style delegation to {decision}. Confidence: {confidence}. Status: {next_steps}. New user query: {new_user_query}"
        
        return {
            "agent_to_run": decision,
            "agent_thought": new_thought,
            "agent_scratchpad": agent_scratchpad + f"\n[SUPERVISOR] Delegating to {decision}. New user query: {new_user_query}",  # Keep scratchpad for tracking
            "recent_observation": None  # Clear observation
        }
        
    else:
        print(" Unclear decision - defaulting to conversation mode")
        
        # Generate clarification response with HTML formatting
        response_prompt = f"""
        You are a helpful real estate assistant specializing in Miami-Dade County property market updates. The user said: "{user_query}"

        
        Be encouraging, helpful, and provide clear guidance on how to proceed with their property search.
        """
        
        response_result = llm.invoke(response_prompt)
        response_content = response_result.content
        
        # Parse HTML content from response
        import re
        match = re.search(r'```html\s*(.*?)\s*```', response_content, re.DOTALL)
        if match:
            html_str = match.group(1)
        else:
            html_str = response_content  # fallback if no wrapper found
        
        response = html_str
        
        return {
            "agent_to_run": "",
            "response": response,
            "agent_thought": f"Unclear user intent. Query: {user_query}. Need clarification. Reasoning: {reasoning}. New user query: {new_user_query}",
            "agent_scratchpad": "",  # Clear scratchpad
            "recent_observation": None  # Clear observation
        }



def summarization_node(state: PropertyState):
    """Summarize user input and transcript"""
    
    print(" Summarization Agent running...")
    
    user_query = state.get("user_query", "")
    # user_transcript = state.get("user_transcript", "")
    summurization_transcript = state.get("summarization_transcript", "")
    print(f"previous generated user transcript summarization - {summurization_transcript[:35]}")

    prompt = f"""
    summarization_task:
    description: >
    Your task is to update the user earlier generated transcript summarization and update it according to the user input.
    Remember your goal is to update only those conditions which user has updated; the rest should remain unchanged.
    For example, if the user wants to update their budget, then only budget-related information in the summarization transcript should change and no other information should be changed.
    
    user_query - 
    {user_query}

    previous generated user transcript summarization - 
    {summurization_transcript}

    expected_output: >
      - If there are no changes, return the previous_summarization_transcript exactly as is.
      - If there are changes, return the previous_summarization_transcript with only the updated details changed, and all other content untouched.(u need to update and return the exact same updated summarization transcript as it is)
    agent: summarization_agent
    """
    result = llm.invoke(prompt)
    summary = result.content
    print(f" Summarization Agent completed. Summary: {summary}")
    return {"summarization_transcript": summary}

def extract_user_preferences_node(state: PropertyState) -> PropertyState:
    """Extract structured, filterable user preferences from summarization transcript"""
    
    print(" Preferences Agent running...")
    
    summary = state.get("summarization_transcript", "")
    user_query = state.get("user_query", "")
    
    print(f" Debug - Summary received: '{str(summary)[:100] if summary else 'None'}{'...' if summary and len(str(summary)) > 100 else ''}'")
    print(f" Debug - User query: '{user_query}'")
    
    # If no summary, create a basic one from user query
    if not summary.strip():
        summary = f"User is requesting: {user_query}. Looking for property-related assistance."
        print(" No summary provided, using user query as fallback")
    
    # Create the prompt template with format instructions
    prompt_template = PromptTemplate(
        template="""
        Extract structured, filterable user preferences from the provided summarization transcript for property search. 
        Focus on **quantitative values, binary attributes, and directly filterable preferences**, while categorizing features into 
        **must-haves, good-to-haves, and things-to-avoid**.

        **1. Extractable Data Categories:**  
        - **Quantitative Features (Numerical Values)**:  
          - Extract Numerical property features only if explicitly mentioned in the transcript.
          - Extract numerical property attributes (e.g., price range, square footage, number of bedrooms).  
          - Ensure numerical values are **always expressed as greater than (>) or less than (<), never as exact values**.  
          
        - **Binary Features (Yes/No Attributes)**:  
          - Extract binary property features only if explicitly mentioned in the transcript.
          - If the transcript does not mention a preference, exclude the binary feature from the output**.
          - Extract binary property features that can be used as filters with their value either as true or false.

        - **Buyer Preferences (Strictly Mapped to SQL-Filterable Columns)**:  
          - **Must_haves:** Essential features that the property must include.  
          - **Good_to_have:** Preferred but non-essential features.  
          - **Things_to_avoid:** Features or property characteristics the buyer explicitly does not want.  
          - Ensure that each mapped column **appears in only one category** (i.e., no overlaps between must_haves, good_to_have, and things_to_avoid).  
          - Mapped column names should be from Numerical and Binary columns only.
          - Make sure the buyer preferences are explicitly mentioned by user in the transcript.

        **2. Feature Mapping Constraints:**  
        - **Numerical_Columns:**  
          `['BedroomsTotal', 'BathroomsTotalDecimal', 'LivingArea', 'YearBuilt', 'LotSizeSquareFeet', 'ListPrice']`  
        - **Binary_Columns:**  
          `['CoolingYN', 'MIAMIRE_PoolYN', 'GarageYN', 'WaterfrontYN', 'HeatingYN', 'AssociationYN', 'ViewYN', 'CarportYN', 'SeniorCommunityYN', 'PetsAllowedYN', 'NewConstructionYN']`  

        **Summarization Transcript:** {summary}
         expected_output: >
                    Output Format:
                    Return a structured JSON output **without any explanations** in the following format, the values here are placeholders and needs to be determined based on the information that you have extracted from the transcript, only keep the information and features that you are able to extract and omit everything else:  

                        
                    {{
                    "property_preferences": {{
                        "quantitative": [
                        {{
                            "column": "mapped_column_name",
                            "condition": "greater than/less than/in between",
                            "value": "value"
                        }},
                        {{
                            "column": "mapped_column_name",
                            "condition": "greater than/less than/in between",
                            "value": "value"
                        }},
                        {{
                            "column": "mapped_binary_column_name",
                            "condition": "equals to",
                            "value": "true/false"
                        }}
                        ....
                        ],
                        "buyer_preferences": {{
                        "must_haves": [
                            {{
                            "feature": "mapped_column_name",
                            "reason": "reason for being added in the must_haves"
                            }}
                            ....
                        ],
                        "good_to_have": [
                            {{
                            "feature": "mapped_column_name",
                            "reason": "reason for being added in the good_to_have"
                            }}
                            ....
                        ],
                        "things_to_avoid": [
                            {{
                            "feature": "mapped_column_name",
                            "reason": "reason for being added in the things_to_avoid"
                            }}
                            ....
                        ]
                        }}
                    }}
                    }}
                        """,
        input_variables=["summary", "user_query"]
    )

    # Format the prompt with the actual values
    formatted_prompt = prompt_template.format(summary=summary, user_query=user_query)
    result = llm.invoke(formatted_prompt)
    
    return {"user_preferences": result.content}  # Return preferences directly as expected by state

def hidden_stretegy_node(state: PropertyState) -> PropertyState:
    """Extract hidden strategies and insights from user preferences and behavior"""
    
    print(" Hidden Strategy Agent running...")
    
    summary = state.get("summarization_transcript", "")
    user_query = state.get("user_query", "")
    user_preferences = state.get("user_preferences", "")
    
    print(f" Debug - Summary: '{str(summary)[:100] if summary else 'None'}{'...' if summary and len(str(summary)) > 100 else ''}'")
    print(f" Debug - User query: '{user_query}'")
    # print(f"🕵️ Debug - Preferences: '{str(user_preferences)[:100] if user_preferences else 'None'}{'...' if user_preferences and len(str(user_preferences)) > 100 else ''}'")

    prompt_template = PromptTemplate(
        template="""
        You are an expert real estate psychologist and market strategist. Analyze the provided user data to extract **hidden strategies** 
        that can enhance property recommendation relevance and improve the user's property search experience.
        
        **Your Task:**
        Extract implicit strategies, unspoken motivations, and hidden insights that are not explicitly stated but can be inferred 
        from the user's preferences, behavior patterns, and context clues.
        
        **Types of Hidden Strategies to Identify:**
        
        1. **Investment vs. Personal Use Indicators:**
           - Signs the user is looking for investment properties vs. personal residence
           - Rental income potential considerations
           - Future resale value focus
        
        2. **Life Stage & Timing Strategies:**
           - Family planning implications (growing family, empty nesters)
           - Career transition indicators
           - Retirement planning signals
        
        3. **Financial Strategy Patterns:**
           - Risk tolerance indicators
           - Cash flow optimization preferences
           - Tax advantage considerations
        
        4. **Lifestyle Optimization:**
           - Work-life balance priorities
           - Social status considerations
           - Convenience vs. cost trade-offs
        
        5. **Market Timing & Negotiation Hints:**
           - Urgency levels and flexibility
           - Seasonal preference patterns
           - Negotiation leverage indicators
        
        6. **Location Strategy Insights:**
           - Commute optimization patterns
           - School district priorities (even if no kids mentioned yet)
           - Neighborhood appreciation potential focus
        
        7. **Risk Mitigation Strategies:**
           - Disaster risk awareness
           - Market volatility concerns
           - Maintenance burden avoidance
        
        **Instructions:**
        - Identify 2-5 key hidden strategies that are **actionable for property recommendation**
        - For each strategy, provide **logical reasoning** based on evidence from the user data
        - Focus on strategies that can **improve recommendation relevance** and **search success**
        - Avoid obvious or explicitly stated preferences
        - Prioritize insights that reveal **deeper motivations** and **unspoken needs**
        
        **User Data:**
        - **Original Query:** {user_query} 
        - **Extracted Preferences:** {summary}
          expected_output: >
         provide only json format output with no other text or explanation.

        Output Format:
        {{
        "hidden_strategies": [
            {{
            "hidden_strategy1": "strategy",
            "reason": "reason to come up with the strategy"
            }},
            {{
            "hidden_strategy2": "strategy",
            "reason": "reason to come up with the strategy"
            }}
            .....
        ]
        }}
            
        """,
        input_variables=["user_query","summary"]
    )
    
    # Format the prompt with the actual values
    formatted_prompt = prompt_template.format(user_query=user_query, summary=summary)
    result = llm.invoke(formatted_prompt)
    
    print(f" Hidden Strategies: {result.content}")
    return {"hidden_strategy": result.content}

#Observation
def summurization_output_node(state: PropertyState):
    """Format and display summarization and preferences output to user"""
    
    import json
    
    print("📋 Summary Output Agent running...")
    
    summurization_transcript = state.get("summarization_transcript", "")
    user_preferences = state.get("user_preferences", {})
    hidden_strategy = state.get("hidden_strategy", {})
    user_query = state.get("user_query", "")
    thought = state.get("agent_thought", "")
    agent_scratchpad = state.get("agent_scratchpad", "")
    
    print(f"📋 Debug - Summary length: {len(str(summurization_transcript)) if summurization_transcript else 0} chars")
    
    # print(f"📋 Output length: {len(formatted_output)} characters")
    agent_scratchpad = agent_scratchpad + "\n" + thought + "\n I have extracted the following user preferences: " + json.dumps(user_preferences) + "\n I have extracted the following hidden strategies: " + json.dumps(hidden_strategy) + "\n All summurization_node tasks are completed"
    
    try:
        return {"summurization_output": {"summarization_transcript": summurization_transcript, "user_preferences": user_preferences, "hidden_strategy": hidden_strategy},"agent_scratchpad": agent_scratchpad}
    except Exception as e:
        print(f"Error in summurization_output_node: {str(e)}")
        return {"summurization_output": {"error":str(e)},"agent_scratchpad": thought + "\n I found some errors in the summurization process. Please try again."}
    
def neighborhood_node(state: PropertyState) -> PropertyState:
    """Summarize user input and transcript"""
    
    print(" neighborhood Agent running...")
    
    user_query = state.get("user_query", "")
    # user_transcript = state.get("user_transcript", "")
    summurization_transcript = state.get("summarization_transcript", "")
    print(f"previous generated user transcript summarization - {summurization_transcript[:35]}")

    prompt = f"""
    neighborhood_task:
    description: >
    Your task is to update the user earlier generated transcript summarization and update it according to the user input.
    Remember your goal is to update only those conditions which user has updated; the rest should remain unchanged.
    For example, if the user wants to update their budget, then only budget-related information in the summarization transcript should change and no other information should be changed.
    
    user_query - 
    {user_query}

    previous generated user transcript summarization - 
    {summurization_transcript}

    expected_output: >
      - If there are no changes, return the previous_summarization_transcript exactly as is.
      - If there are changes, return the previous_summarization_transcript with only the updated details changed, and all other content untouched.(u need to update and return the exact same updated summarization transcript as it is)
    agent: summarization_agent
    """
    result = llm.invoke(prompt)
    summary = result.content
    print(f" Summarization Agent completed. Summary: {summary}")
    return {"summarization_transcript": summary}    

def neighborhood_output_node(state: PropertyState) -> PropertyState:
    "showing the final neighborhoods"
    result=["Silver Bluff", "Coral Gate"]
    


    thought = state.get("agent_thought", "")
    agent_scratchpad = state.get("agent_scratchpad", "")
    
    
    # print(f"📋 Output length: {len(formatted_output)} characters")
    agent_scratchpad = agent_scratchpad + "\n" + thought + "\n I have extracted recommended_neighborhood for user: " + str(result) + "\n All neighborhoods tasks are completed"
 

    return {"recommended_neighborhoods":result,"agent_scratchpad":agent_scratchpad }

def router(state: PropertyState) -> Literal["summurization_node", "neighborhood_node", END]:
    """
    Smart Router - Routes based on supervisor's intelligent decisions for 4 main nodes
    Returns END for normal conversation (when agent_to_run is empty)
    """
    agent_to_run = state.get("agent_to_run", "")
    
    print(f"🔀 Router received: '{agent_to_run}'")
    
    # Handle normal conversation (no workflow trigger)
    if not agent_to_run or agent_to_run == "":
        print("💬 Normal conversation - ending workflow")
        return END
    # Handle only the 4 main supervisor decisions
    if agent_to_run == "summurization_node":
        return "summurization_node"
    elif agent_to_run == "neighborhood_node":
        return "neighborhood_node"
    else:
        print(f"⚠️ Unknown node: {agent_to_run} - ending workflow")
        return END



graph=StateGraph(PropertyState)

graph.add_node("supervisor_node", supervisor_node)
graph.add_node("summurization_node", summarization_node)
graph.add_node("extract_user_preferences_node", extract_user_preferences_node)
graph.add_node("hidden_stretegy_node", hidden_stretegy_node)
graph.add_node("summury_output_node", summurization_output_node)

graph.add_node("neighborhood_node", neighborhood_node)
graph.add_node("neighborhood_output_node", neighborhood_output_node)


graph.add_edge(START, "supervisor_node")
graph.add_conditional_edges('supervisor_node', router)
graph.add_edge("summurization_node", "extract_user_preferences_node")
graph.add_edge("summurization_node", "hidden_stretegy_node")
graph.add_edge("extract_user_preferences_node", "summury_output_node")
graph.add_edge("hidden_stretegy_node", "summury_output_node")
graph.add_edge("summury_output_node", "supervisor_node")


# Sequential neighborhood workflow
graph.add_edge("neighborhood_node", "neighborhood_output_node")
graph.add_edge("neighborhood_output_node", "supervisor_node")

workflow = graph.compile()
workflow