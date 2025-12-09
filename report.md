# Report: AI Engineer Takehome Assignment

## 1. Approach: Why LLM-Based Extraction?

I chose to use GPT-4o-mini with OpenAI's structured output feature for PDF extraction, paired with Pydantic validation. Here's why:

### The Problem
Airworthiness Directives aren't just unstructured text, they're semi-structured legal documents with implicit logic. The challenge isn't just extracting text, it's understanding statements like:

> "except those on which Airbus modification (mod) 24591 has been embodied in production"

This requires parsing:
- Negation logic ("except those")
- Modification references with IDs
- Context about where modifications were applied (production vs. service)
- The implication that this is an exclusion rule

### Why Not Traditional NLP?
I initially considered rule-based extraction with regex patterns and NLP libraries like spaCy, but quickly realized this wouldn't scale:

1. **Variability in phrasing**: ADs use inconsistent language across authorities (FAA vs EASA)
2. **Implicit logic**: Terms like "except," "and," "those on which" require semantic understanding
3. **Context dependency**: The same phrase means different things in different sections

A rule-based system would become a maintenance problem in a long term, with dozens of patterns for each edge case.

### Why LLM Over VLM?
I chose text extraction (via pdfplumber) + LLM over Vision Language Models because:

1. **AD PDFs are text-heavy**: These aren't forms or diagrams
2. **Cost efficiency**: Text-based LLMs are cheaper and faster than VLMs
3. **Better extraction accuracy**: pdfplumber is enough to reliably extracts text from PDF text layers

VLMs would be useful for ADs with critical diagrams or handwritten annotations, but that wasn't the case here.

### The Structured Output Advantage
OpenAI's structured output feature with JSON schema validation was crucial. Instead of hoping the LLM returns valid JSON, I can guarantee it conforms to my Pydantic schema. This eliminates an entire class of parsing errors.

---

## 2. Challenges and Edge Cases

### Challenge 1: Modification Constraint Logic
The biggest challenge was correctly interpreting modification exclusions. Consider:

> "except those on which have Airbus Service Bulletin (SB) A320-57-1089 at Revision 04 has been embodied in service"

This requires understanding:
- The modification ID: `SB A320-57-1089`
- The revision number: `Rev 04`
- Where it was applied: `service` (not production)
- That this is an *exclusion*: `excludes: true`

**My solution:** I crafted detailed extraction rules in the prompt, explicitly mapping phrases to schema fields:
```
"except those on which [mod] embodied" → excludes: true
"embodied in production" → applied_in: "production"
"embodied in service" → applied_in: "service"
```

I also validated this logic in the evaluator by checking if an aircraft has a modification with matching ID and revision.

### Challenge 2: MSN Range Ambiguity
Some ADs say "all MSN" but then list specific exclusions. Others list only included MSNs. I needed to distinguish between:
- **Inclusive logic**: "all MSN except X, Y, Z" → `all_msns: true` with exclusion lists
- **Exclusive logic**: "only MSN X, Y, Z" → `all_msns: false` with inclusion lists

**My solution:** I used an `MSNConstraint` model with three fields:
- `all_msns: bool` (default: true)
- `specific_msns: List[int]` (can be inclusions or exclusions)
- `msn_ranges: List[MSNRange]` (can be inclusions or exclusions)

The evaluator interprets these based on the `all_msns` flag.

### Challenge 3: Model Name Variations and Aircraft Variants
The FAA AD lists "DC-10-30F (KC-10A and KDC-10)" as a single model entry. This posed a critical design question about how to represent model variants.

**Initial Approach (Brittle String Matching):**
I initially kept it as one model string `"DC-10-30F (KC-10A and KDC-10)"` to preserve the original structure from the AD. This avoided introducing interpretation errors, but meant test aircraft must match the exact string (including parentheses), which was:
- Error-prone
- Didn't capture the semantic meaning
- Made evaluation logic unnecessarily complex

**Improved Solution (Variant-Based Schema):**
I redesigned the schema to properly handle aircraft variants. The AD actually means: **"DC-10-30F model, but only KC-10A and KDC-10 variants are applicable"**

I added a `variants` field to the schema:

```python
class ModelApplicability(BaseModel):
    model: str  # e.g., "DC-10-30F"
    variants: Optional[List[str]]  # e.g., ["KC-10A", "KDC-10"]
    # If None/null, all variants are applicable

class Aircraft(BaseModel):
    model: str  # e.g., "DC-10-30F"
    variant: Optional[str]  # e.g., "KC-10A"
```

**Evaluation Logic:**
The evaluator now performs variant matching:
1. If the AD specifies no variants (null), all variants of that model are applicable
2. If the AD specifies specific variants, only aircraft with matching variants are applicable
3. If an aircraft has no variant specified when the AD requires specific variants, it's not applicable

**Example Results:**
- `DC-10-30F` (no variant) → **NOT applicable** (AD requires specific variants)
- `DC-10-30F` (KC-10A variant) → **applicable** 
- `DC-10-30F` (KDC-10 variant) → **applicable**
- `DC-10-30F` (civilian variant) → **NOT applicable** (not in required variant list)


### Challenge 4: Validation Failures
Initially, the LLM occasionally returned invalid data (missing required fields, wrong types). Pydantic validation caught these, but I needed retries.

**My solution:** I used OpenAI's strict schema mode, which forces the model to output valid JSON. This eliminated validation errors almost entirely.

---

## 3. Limitations and Future Improvements

### Current Limitations

1. **No confidence scoring**: The system doesn't quantify extraction confidence. If the LLM misinterprets an AD, there's no signal that something went wrong.

2. **Limited error recovery**: If extraction fails (API error, validation error), the system logs it and moves on. There's no retry logic with adjusted prompts.

3. **Model name normalization**: While we now properly handle variants, exact string matching for model names means "A320-214" won't match "A320-214 " (trailing space) or "A320214" (no hyphen). A production system needs fuzzy matching and normalization.

4. **No table extraction**: Some ADs have compliance tables. Currently, I rely on the LLM to interpret these from text, but dedicated table extraction (via pdfplumber's table detection) would be more reliable.

5. **Revision number parsing**: I extract revisions as strings ("Rev 04"), but don't normalize them. "Rev 04", "Rev. 04", "Revision 04" should all be equivalent.

6. **Cost at scale**: At $0.15 per 1M input tokens and ~3,000 tokens per AD, processing thousands of ADs would cost real money. Caching, batch loadig or exploring cheaper model would help.

### What I'd Do Differently With More Time

1. **Implement a validation layer**: After extraction, I'd use a second LLM call to "fact-check" the extracted data against the original text. Ask: "Does this JSON accurately represent the AD?"

2. **Add confidence scoring**: Use LLM to rate confidence (1-10) for each extracted field. Flag low-confidence extractions for manual review.

3. **Add fuzzy model matching**: Use semantic similarity to match aircraft models, handling typos and variations.

4. **Handle multi-document ADs**: Some ADs reference other ADs or Service Bulletins. I'd add a document linking layer to trace these references.

5. **Optimize costs**: Try GPT-4o-mini with prompt caching, or fine-tune a smaller model on AD extraction if we had enough labeled data.

---

## 4. Trade-offs and Design Decisions

### LLM vs. Rule-Based: Why I Chose LLM

The core trade-off was flexibility vs. control:

Rule-based extraction gives you precise control but requires exhaustive pattern matching:
- [PROS] Predictable, deterministic
- [PROS] No API costs
- [CONS] Vulnerable to phrasing variations
- [CONS] High maintenance
- [CONS] Can't handle new structures

LLM-based extraction trades some control for adaptability:
- [PROS] Handles phrasing variations naturally
- [PROS] Understands semantic negation and context
- [PROS] Generalizes to new AD structures
- [CONS] Non-deterministic (though structured output helps)
- [CONS] API costs and latency
- [CONS] Potential hallucinations

Given that ADs have variable structure and complex logic, I chose the LLM approach. The key was constraining it with structured output to get the best of both worlds: semantic understanding + guaranteed schema structure.

### Pydantic Validation: Safety Net

I used Pydantic not just for parsing, but as a contract between the LLM and the evaluator. The schema enforces:
- Required fields (no missing data)
- Type constraints (MSNs are ints, not strings)
- Enum validation (issuing authority must be "FAA" or "EASA")

This caught issues early. For example, the LLM initially returned MSNs as strings ("48400" instead of 48400). Pydantic rejected this, forcing me to fix the prompt.

### GPT-4o-mini vs. GPT-4o: Speed Over Perfection

I chose GPT-4o-mini instead of GPT-4o because:
- Cost: 16x cheaper (~$0.15/M tokens vs ~$2.50/M)
- Speed: Faster responses (important for batch processing)
- Good enough: For structured extraction with schema validation, mini is sufficient

If extraction quality becomes an issue, I can easily swap in GPT-4o, but so far, mini handles it well.

---

## 5. Validation and Correctness

### How I Validated Results

1. **Manual inspection**: I read both ADs (EASA and FAA) and hand-verified the extracted JSON matched the source documents

2. **Test aircraft coverage**: I used the provided test aircraft

3. **Cross-reference with AD text**: For each "YES" or "NO" in the evaluation, I traced back to the AD to confirm the logic was correct

### Key Validation Findings

- **EASA AD correctly excludes** A320-232 with mod 24591 (production modification)
- **EASA AD correctly excludes** A320-214 with SB A320-57-1089 Rev 04 (service modification)
- **FAA AD correctly includes** all MD-11, MD-11F, MD-10-10F, MD-10-30F variants
- **FAA AD variant handling correctly implemented**: 
  - DC-10-30F (no variant) → **NOT applicable** (AD requires KC-10A or KDC-10 variants only)
  - DC-10-30F (KC-10A variant) → **applicable** ✓
  - DC-10-30F (KDC-10 variant) → **applicable** ✓
  
The variant-based solution successfully resolves the model matching challenge, allowing precise evaluation of aircraft with specific variant requirements.