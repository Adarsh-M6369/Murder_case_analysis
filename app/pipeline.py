from app.image_analysis import analyze_image_for_causes
from app.rag_lookup import retrieve_punishment_for_cause


async def run_pipeline(image_path: str):
    causes = await analyze_image_for_causes(image_path)

    print(f"\nExtracted causes: {causes}")
    print(f"Number of causes: {len(causes)}\n")

    results = []
    for i, cause in enumerate(causes):
        print(f"Retrieving punishment for cause {i+1}: {cause}")
        matched_clauses = retrieve_punishment_for_cause(cause, k=1)
        results.append({
            "cause_number": i + 1,
            "hypothetical_cause": cause,
            "matched_ipc_section": matched_clauses[0] if matched_clauses else "No matching section found.",
        })

    return results