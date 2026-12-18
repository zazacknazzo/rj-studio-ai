# RJ Studio AI Domain Language

RJ Studio AI manages the relationship between RJ Studio and its Customers, from the first WhatsApp Message through service completion and revenue attribution.

## Customer relationship

**Customer**:
A person who contacts or receives service from RJ Studio.
_Avoid_: User, account, contact

**Lead**:
A Customer's active commercial opportunity with RJ Studio.
_Avoid_: Prospect, contact

**Conversation**:
The continuing exchange between RJ Studio and one Customer under one channel identity. Cross-provider identity is not implied.
_Avoid_: Chat, thread, session

**Message**:
One inbound or outbound communication within a Conversation.
_Avoid_: Event, payload

**Intent**:
The Customer's current purpose in a Message or Conversation, such as asking a question or seeking an Appointment.
_Avoid_: Command, category

**Human Handoff**:
The transfer of responsibility for a Conversation from automation to an RJ Studio team member.
_Avoid_: Escalation, takeover

## Salon operations

**Service**:
A beauty treatment offered by RJ Studio.
_Avoid_: Product, procedure

**Professional**:
An RJ Studio team member qualified to perform one or more Services.
_Avoid_: Provider, employee

**Appointment**:
A reserved time for a Customer to receive one or more planned Services at RJ Studio.
_Avoid_: Booking, schedule

**Completed Service**:
A Service occurrence that RJ Studio actually delivered to a Customer.
_Avoid_: Finished appointment

**Salon Knowledge**:
Approved facts about RJ Studio, including Services, Professionals, hours, prices, policies, and care guidance.
_Avoid_: Prompt context, knowledge base

## Commercial behavior

**Next Best Action**:
The most appropriate next commercial or support step for a Lead, based on current evidence and policy.
_Avoid_: Recommendation, automation step

**Lead Stage**:
The Lead's current position in the commercial journey.
_Avoid_: Status, funnel column

**Lead Source**:
The attributable origin of a Lead, such as a campaign, referral, or direct contact.

**Automatic Reply**:
The fixed response returned by V0 after an accepted inbound Message.
_Avoid_: AI response, bot response

## Platform

**WhatsApp Provider**:
The external system that carries WhatsApp Messages between RJ Studio AI and Customers.
_Avoid_: Gateway, vendor

**Tenant**:
An independently configured business in the assisted pilot or a future SaaS platform. In the historical single-business line, the only business is RJ Studio.
_Avoid_: Customer, account, workspace
