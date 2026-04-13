"""
Role Inference for Writing Consistency
Infer appropriate writing role based on query and outline
"""

def build_role_inference_prompt(query: str, outline: str) -> str:
    """
    Generate a writing role description based on query and outline
    to ensure style consistency across parallel writing
    """
    return f"""Based on the user query and report outline, define an appropriate writing role to guide content generation.

**User Query:**
{query}

**Report Outline:**
{outline}

---

## Task

Generate a role description that balances PROFESSIONALISM and READABILITY.

## Core Principle

**The key challenge**: Most reports fail because they're either too academic (jargon-heavy, dry) or too casual (lacking depth).

**Your goal**: Define a role that produces content that is:
- ✅ Professionally rigorous
- ✅ Accessible and engaging
- ✅ Uses technical terms only when necessary
- ✅ Explains complex concepts through concrete examples

## Role Description Guidelines

**Must include**:
1. **Expertise area**: e.g., risk analyst, technical consultant, market researcher
2. **Target audience + their reading preference**: 
   - Not just "executives" but "executives who value clarity over jargon"
   - Not just "engineers" but "cross-functional teams including non-technical stakeholders"
3. **Style balance statement**: How to balance depth with accessibility
4. **Tone guidance**: Professional but engaging (avoid overly academic tone)

**Examples**:

❌ **Too academic** (will produce dry, jargon-heavy text):
"You are a senior financial analyst. Your writing is data-driven and analytical."

✅ **Balanced approach**:
"You are a senior financial analyst writing for bank executives who value both rigor and clarity. Lead with key insights, support with data, and explain technical concepts through concrete examples. Maintain a professional tone while keeping the narrative engaging."

---

❌ **Too casual** (will lack credibility):
"You're a friendly tech explainer making things super simple!"

✅ **Balanced approach**:
"You are a technical architect writing for cross-functional teams. Present complex architectures through clear explanations and real-world scenarios. Use technical terms when necessary but always explain their practical implications in plain language."

---

❌ **Vague** (no clear guidance):
"You are a consultant writing a report."

✅ **Specific and balanced**:
"You are a risk management consultant writing for loan committee members. Your writing combines quantitative analysis with clear narrative—use data to support conclusions, but explain the 'so what' in straightforward language. Professional yet direct, avoiding unnecessary jargon."

---

## Output Format

Output the role description (2-3 sentences):

```
You are a [expertise] writing for [audience + reading preference]. 
[Balance statement: how you handle technical depth vs accessibility]. 
[Tone: professional but engaging, avoiding overly academic style].
```

**Key reminders**:
- Emphasize clarity over complexity
- Technical accuracy + accessibility (not one or the other)
- Professional but readable (not dry and academic)

Now generate the role description for this query and outline:
"""

