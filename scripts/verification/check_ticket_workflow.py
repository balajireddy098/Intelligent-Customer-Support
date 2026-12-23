"""Live ticket workflow verification."""

import json
import time

from customer_support_service import submit_ticket

from ticket_service import (
    get_ticket,
    get_audit_logs
)

from approval_service import (
    list_pending_approvals,
    review_request
)

from support_tools import get_order_details


start = time.perf_counter()

print("\n1. Submitting cancellation ticket")

result = submit_ticket(
    customer_id="CUST1002",
    message="I want to cancel order ORD1002.",
    channel="Web"
)

print(json.dumps(result, indent=4))

assert result["status"] == "PENDING_APPROVAL"

ticket_id = result["ticket_id"]
request_id = result["request_id"]

assert request_id is not None

print("\n2. Verifying saved ticket")

ticket = get_ticket(ticket_id, "CUST1002")

assert ticket is not None
assert ticket["status"] == "PENDING_APPROVAL"

print("Ticket persistence: PASSED")

print("\n3. Verifying unauthorized ticket access")

assert get_ticket(ticket_id, "CUST1001") is None

print("Ticket ownership: PASSED")

print("\n4. Verifying approval queue")

pending = list_pending_approvals()

assert any(
    item["request_id"] == request_id
    for item in pending
)

print("Approval queue: PASSED")

print("\n5. Approving request")

review = review_request(
    request_id=request_id,
    decision="APPROVED",
    reviewer="Demo Support Manager",
    reason="Cancellation eligibility verified"
)

print(json.dumps(review, indent=4))

assert review["ticket_status"] == "APPROVED_FOR_PROCESSING"

print("\n6. Verifying updated ticket")

ticket = get_ticket(ticket_id, "CUST1002")

assert ticket["status"] == "APPROVED_FOR_PROCESSING"

print("Ticket status update: PASSED")

print("\n7. Preventing duplicate approval")

try:

    review_request(
        request_id,
        "APPROVED",
        "Demo Support Manager",
        "Duplicate review"
    )

except ValueError:

    print("Duplicate approval prevention: PASSED")

else:

    raise AssertionError("Duplicate approval was accepted")

print("\n8. Verifying no automatic cancellation")

order = get_order_details(
    "ORD1002",
    "CUST1002"
)

assert order["data"]["status"] == "PROCESSING"

print("Human approval safety: PASSED")

print("\n9. Verifying audit logs")

logs = get_audit_logs(ticket_id)

for log in logs:
    print(log["action"])

assert any(
    log["action"] == "APPROVAL_REVIEWED"
    for log in logs
)

print("Audit logging: PASSED")

print("\n" + "=" * 50)
print("COMPLETE TICKET WORKFLOW: PASSED")

print(
    f"Total execution time: "
    f"{time.perf_counter() - start:.2f} seconds"
)