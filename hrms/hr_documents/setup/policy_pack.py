"""Starter policy pack: 19 information-security policies mapped to ISO/IEC 27001:2022 Annex A, and 9 HR
and conduct policies. Installed as Draft for each company; HR adapts, assigns an owner, sets who each
policy applies to, and publishes through the approval workflow.

`{company}` in any text is replaced with the company name when the pack is installed.
"""

from html import escape

ISO_TITLES = {
	"A.5.1": "Policies for information security",
	"A.5.2": "Information security roles and responsibilities",
	"A.5.4": "Management responsibilities",
	"A.5.9": "Inventory of information and other associated assets",
	"A.5.10": "Acceptable use of information and other associated assets",
	"A.5.11": "Return of assets",
	"A.5.12": "Classification of information",
	"A.5.13": "Labelling of information",
	"A.5.14": "Information transfer",
	"A.5.15": "Access control",
	"A.5.17": "Authentication information",
	"A.5.18": "Access rights",
	"A.5.19": "Information security in supplier relationships",
	"A.5.20": "Addressing information security within supplier agreements",
	"A.5.21": "Managing information security in the ICT supply chain",
	"A.5.22": "Monitoring, review and change management of supplier services",
	"A.5.24": "Information security incident management planning and preparation",
	"A.5.25": "Assessment and decision on information security events",
	"A.5.26": "Response to information security incidents",
	"A.5.27": "Learning from information security incidents",
	"A.5.28": "Collection of evidence",
	"A.5.29": "Information security during disruption",
	"A.5.30": "ICT readiness for business continuity",
	"A.5.34": "Privacy and protection of PII",
	"A.6.1": "Screening",
	"A.6.2": "Terms and conditions of employment",
	"A.6.3": "Information security awareness, education and training",
	"A.6.4": "Disciplinary process",
	"A.6.5": "Responsibilities after termination or change of employment",
	"A.6.6": "Confidentiality or non-disclosure agreements",
	"A.6.7": "Remote working",
	"A.6.8": "Information security event reporting",
	"A.7.1": "Physical security perimeters",
	"A.7.2": "Physical entry",
	"A.7.3": "Securing offices, rooms and facilities",
	"A.7.4": "Physical security monitoring",
	"A.7.7": "Clear desk and clear screen",
	"A.8.1": "User endpoint devices",
	"A.8.2": "Privileged access rights",
	"A.8.5": "Secure authentication",
	"A.8.8": "Management of technical vulnerabilities",
	"A.8.13": "Information backup",
	"A.8.15": "Logging",
	"A.8.25": "Secure development life cycle",
	"A.8.26": "Application security requirements",
	"A.8.27": "Secure system architecture and engineering principles",
	"A.8.28": "Secure coding",
	"A.8.29": "Security testing in development and acceptance",
	"A.8.32": "Change management",
}

SEC = "Information Security"
HR = "HR and Conduct"

# Each policy: code, title, category, for_everyone, audience, iso controls, summary, purpose, sections.
# A section is (heading, [items]); items are bullet points. for_everyone=False leaves Applies To empty
# so HR must choose the departments, designations or roles before publishing.
POLICIES = [
	{
		"code": "ISP-01",
		"title": "Information Security Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees, contractors and anyone using {company} information or systems.",
		"iso": ["A.5.1", "A.5.2", "A.5.4"],
		"summary": "The top-level commitment to protect the confidentiality, integrity and availability of "
		"{company} information, and who is responsible for what.",
		"purpose": "This policy sets out how {company} protects the information it holds about its guests, "
		"customers, employees and business, and gives direction to every other information security policy.",
		"sections": [
			(
				"Commitment",
				[
					"Management supports information security and provides the people, time and budget to "
					"carry out these policies.",
					"Information is protected according to how sensitive it is and how much harm its loss, "
					"change or unavailability would cause.",
					"Security requirements are considered when new systems, suppliers or processes are introduced.",
					"Legal, regulatory and contractual requirements, including data protection obligations, are "
					"identified and met.",
				],
			),
			(
				"Roles and responsibilities",
				[
					"Management approves this policy, sets security objectives and reviews progress at least "
					"once a year.",
					"An Information Security Lead, appointed by management, coordinates the security programme, "
					"maintains the policy set and reports on risks and incidents.",
					"Department heads make sure their teams follow these policies and that access in their area "
					"is appropriate.",
					"Every employee protects the information they handle, follows these policies and reports "
					"suspected incidents immediately.",
				],
			),
			(
				"Supporting policies",
				[
					"This policy is supported by the topic-specific policies in this set, including Acceptable "
					"Use, Access Control, Information Classification, Incident Reporting and others.",
					"Where a topic-specific policy is stricter than this one, the stricter rule applies.",
				],
			),
		],
	},
	{
		"code": "ISP-02",
		"title": "Acceptable Use Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees and contractors who use {company} devices, accounts, networks or data.",
		"iso": ["A.5.10"],
		"summary": "What you may and may not do with company devices, accounts, email, internet and data.",
		"purpose": "This policy explains the acceptable use of {company} information and technology so that "
		"they are used safely, lawfully and for business purposes.",
		"sections": [
			(
				"You must",
				[
					"Use company systems mainly for work. Limited personal use is allowed if it does not "
					"interfere with work, cost the company money or break any policy.",
					"Keep your passwords and access cards to yourself and lock your screen when you step away.",
					"Install software only from sources approved by IT.",
					"Report lost or stolen devices, and anything that looks like a security problem, immediately.",
				],
			),
			(
				"You must not",
				[
					"Access, store or send material that is illegal, offensive, discriminatory or harassing.",
					"Try to get around security controls, access information you are not authorised to see, or "
					"use another person's account.",
					"Copy company or guest information to personal devices, personal email or unapproved cloud "
					"services.",
					"Connect unknown USB devices or personal equipment to the company network without approval.",
					"Use company systems to run a private business or for gambling, cryptocurrency mining or "
					"similar activity.",
				],
			),
			(
				"Monitoring",
				[
					"{company} may monitor the use of its systems, within the law, to protect its information "
					"and investigate misuse. You should not expect privacy when using company systems.",
				],
			),
		],
	},
	{
		"code": "ISP-03",
		"title": "Confidentiality and Non-Disclosure Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees, interns and contractors.",
		"iso": ["A.6.6"],
		"summary": "Keeping company, guest and colleague information confidential during and after employment.",
		"purpose": "This policy explains what confidential information is and how you must protect it.",
		"sections": [
			(
				"Confidential information includes",
				[
					"Guest, customer and supplier details, bookings, preferences and payment information.",
					"Employee records, salaries, medical information and disciplinary matters.",
					"Prices, contracts, business plans, financial results and supplier terms not made public.",
					"System passwords, network details and security arrangements.",
				],
			),
			(
				"Your obligations",
				[
					"Use confidential information only to do your job and share it only with people who need it "
					"for their work.",
					"Do not discuss confidential matters in public places or on social media.",
					"These obligations continue after your employment ends.",
					"Contractors and suppliers with access to confidential information must sign a "
					"non-disclosure agreement before access is given.",
				],
			),
			(
				"Disclosure required by law",
				[
					"If you are asked by an authority to disclose confidential information, tell your manager "
					"or HR first unless the law prevents you.",
				],
			),
		],
	},
	{
		"code": "ISP-04",
		"title": "Access Control and Password Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All users of {company} systems; administrators have extra duties under ISP-13.",
		"iso": ["A.5.15", "A.5.17", "A.5.18", "A.8.5"],
		"summary": "Access is given only as needed for your job, and passwords and multi-factor "
		"authentication protect every account.",
		"purpose": "This policy makes sure only authorised people can access {company} systems and information.",
		"sections": [
			(
				"Access",
				[
					"Access is granted on the principle of least privilege: only what is needed for the role.",
					"Requests for access are approved by the department head and recorded.",
					"Access is changed promptly when someone changes role, and removed on their last day.",
					"Department heads review the access of their team at least every six months.",
				],
			),
			(
				"Passwords and authentication",
				[
					"Passwords are at least 12 characters, or a passphrase, and are not reused across systems.",
					"Multi-factor authentication is used wherever the system supports it, and always for email, "
					"remote access and administrator accounts.",
					"Never share passwords or write them where others can see them. A company-approved password "
					"manager may be used.",
					"Change your password immediately if you think it has been seen or stolen, and report it.",
				],
			),
			(
				"Shared and generic accounts",
				[
					"Shared accounts are avoided. Where one is unavoidable, it has a named owner and its password "
					"is changed whenever someone with access leaves.",
				],
			),
		],
	},
	{
		"code": "ISP-05",
		"title": "Information Classification and Handling Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees who create, store or share information.",
		"iso": ["A.5.12", "A.5.13", "A.5.14"],
		"summary": "Four levels of information sensitivity and how each must be stored, shared and destroyed.",
		"purpose": "This policy helps everyone recognise how sensitive information is and handle it correctly.",
		"sections": [
			(
				"Classification levels",
				[
					"Public: approved for anyone, such as published prices and marketing material.",
					"Internal: for employees only, such as rosters, internal notices and procedures.",
					"Confidential: limited to people who need it, such as guest data, contracts and employee "
					"records.",
					"Restricted: the most sensitive, such as payment card data, passwords, salary lists and "
					"medical information.",
				],
			),
			(
				"Handling rules",
				[
					"Confidential and Restricted documents are marked as such where practical.",
					"Restricted information is stored only in approved systems with access control and is never "
					"sent by personal email or messaging apps.",
					"Confidential and Restricted information sent outside the company uses approved, protected "
					"channels.",
					"Paper documents with Confidential or Restricted information are shredded, and storage media "
					"are securely wiped or destroyed when no longer needed.",
				],
			),
		],
	},
	{
		"code": "ISP-06",
		"title": "Asset Management and Return of Assets Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees issued with company equipment, keys, cards or data.",
		"iso": ["A.5.9", "A.5.11"],
		"summary": "Company equipment is recorded, looked after, and returned when you leave or change role.",
		"purpose": "This policy makes sure {company} knows what information assets it has, who is responsible "
		"for them, and that they come back when no longer needed.",
		"sections": [
			(
				"Inventory and ownership",
				[
					"IT keeps an inventory of computers, phones, tablets, network equipment and key systems, each "
					"with a named owner.",
					"Equipment issued to an employee is recorded against their name.",
				],
			),
			(
				"Looking after assets",
				[
					"Take reasonable care of equipment issued to you and do not lend it to others.",
					"Report loss, theft or damage immediately.",
				],
			),
			(
				"Return of assets",
				[
					"On or before your last day, return all equipment, keys, access cards, uniforms and documents.",
					"Company information on personal devices must be deleted, and you confirm this in writing.",
					"HR checks returns against the inventory as part of the exit process.",
				],
			),
		],
	},
	{
		"code": "ISP-07",
		"title": "Clean Desk and Clear Screen Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees, including front office and back office staff.",
		"iso": ["A.7.7"],
		"summary": "Lock your screen and put away sensitive papers whenever you leave your workspace.",
		"purpose": "This policy reduces the risk of information being seen or taken from unattended desks and "
		"screens.",
		"sections": [
			(
				"Rules",
				[
					"Lock your computer whenever you leave it, even briefly. Screens lock automatically after a "
					"short period of inactivity.",
					"At the end of the day, store Confidential and Restricted papers in a locked drawer or cabinet.",
					"Do not leave passports, guest registration cards, payment slips or keys unattended at "
					"reception or on desks.",
					"Collect printouts immediately and do not leave sensitive documents on printers.",
					"Position screens at guest-facing counters so guests cannot read them.",
				],
			),
		],
	},
	{
		"code": "ISP-08",
		"title": "Remote Work and Mobile Device (BYOD) Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "Employees who work away from company premises or use personal devices for work.",
		"iso": ["A.6.7", "A.8.1"],
		"summary": "Security rules for working remotely and for using phones, laptops and personal devices.",
		"purpose": "This policy protects company information that is accessed outside the office or on mobile "
		"and personal devices.",
		"sections": [
			(
				"Devices",
				[
					"Devices used for work have a screen lock, up-to-date software and, where available, "
					"encryption and remote wipe.",
					"Personal devices may access company email or apps only if they meet these requirements and "
					"are registered with IT.",
					"If a device used for work is lost or stolen, report it immediately so access can be removed.",
				],
			),
			(
				"Working remotely",
				[
					"Remote work requires your manager's approval.",
					"Use secure networks. Avoid public Wi-Fi for company work unless connected through an approved "
					"secure connection.",
					"Make sure others, including family members, cannot see or overhear confidential information.",
					"Do not print company documents at home unless you can store and destroy them securely.",
				],
			),
		],
	},
	{
		"code": "ISP-09",
		"title": "Email, Internet and Social Media Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees.",
		"iso": ["A.5.10", "A.5.14"],
		"summary": "Safe use of email and the internet, avoiding phishing, and what you may post about work.",
		"purpose": "This policy explains how to use email, the internet and social media safely and responsibly.",
		"sections": [
			(
				"Email and messaging",
				[
					"Be cautious with links and attachments, especially from unknown senders or messages that "
					"create urgency. Report suspected phishing to IT.",
					"Check the recipient before sending confidential information.",
					"Use company email for company business. Do not forward company email to personal accounts.",
				],
			),
			(
				"Social media",
				[
					"Only authorised staff may speak for {company} on social media.",
					"Do not post confidential information, guest details or photographs of guests without consent.",
					"Do not post content that could harm the reputation of {company}, its guests or colleagues.",
					"Make clear that personal opinions are your own.",
				],
			),
		],
	},
	{
		"code": "ISP-10",
		"title": "Information Security Incident Reporting Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees and contractors.",
		"iso": ["A.6.8", "A.5.24", "A.5.25", "A.5.26", "A.5.27", "A.5.28"],
		"summary": "Report any suspected security incident immediately, and how incidents are handled.",
		"purpose": "This policy makes sure security incidents are reported quickly and handled consistently.",
		"sections": [
			(
				"What to report",
				[
					"Lost or stolen devices, documents, keys or access cards.",
					"Suspected phishing, malware, unusual system behaviour or unauthorised access.",
					"Information sent to the wrong person or disclosed by mistake.",
					"Any breach of these policies that could put information at risk.",
				],
			),
			(
				"How to report",
				[
					"Report immediately to your manager and the Information Security Lead or IT, by phone or in "
					"person if urgent. Do not wait until you are sure.",
					"Do not investigate yourself, delete evidence or contact the suspected attacker.",
					"Reporting in good faith will never lead to disciplinary action, even if you made the mistake.",
				],
			),
			(
				"How incidents are handled",
				[
					"The Information Security Lead assesses each report, decides the response and keeps a record.",
					"Evidence is preserved where an incident may lead to legal or disciplinary action.",
					"Where personal data is affected, management decides whether guests, employees or authorities "
					"must be notified.",
					"Lessons learned are reviewed and used to improve controls.",
				],
			),
		],
	},
	{
		"code": "ISP-11",
		"title": "Privacy and Personal Data Protection Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees who handle personal information about guests, customers or colleagues.",
		"iso": ["A.5.34"],
		"summary": "Collecting, using and keeping personal information lawfully, fairly and only as needed.",
		"purpose": "This policy sets out how {company} protects the personal information of guests, customers, "
		"employees and others.",
		"sections": [
			(
				"Principles",
				[
					"Collect only the personal information needed for a clear business purpose, and tell people "
					"why it is collected.",
					"Use it only for that purpose, keep it accurate, and keep it no longer than needed.",
					"Protect it according to the Information Classification and Handling Policy.",
					"Share it with third parties only when there is a business need and appropriate safeguards.",
				],
			),
			(
				"Individuals' requests",
				[
					"Requests from people to see, correct or delete their information are passed to HR or the "
					"Information Security Lead without delay.",
				],
			),
			(
				"Special care",
				[
					"Passport copies, ID cards, payment details, medical information and children's information "
					"are Restricted.",
					"CCTV footage is viewed only by authorised staff and kept for a limited period.",
				],
			),
		],
	},
	{
		"code": "ISP-12",
		"title": "Information Security Awareness and Training Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees and contractors.",
		"iso": ["A.6.3"],
		"summary": "Everyone receives security training when they join and at least once a year.",
		"purpose": "This policy makes sure everyone knows the security risks they face and how to follow these "
		"policies.",
		"sections": [
			(
				"Requirements",
				[
					"New employees complete security induction, including acknowledging these policies, within "
					"their first week.",
					"All employees complete refresher training and re-acknowledge applicable policies every year.",
					"Staff with special responsibilities, such as administrators and finance staff, receive "
					"additional training for their role.",
					"Records of training and acknowledgements are kept by HR.",
				],
			),
		],
	},
	{
		"code": "ISP-13",
		"title": "Privileged Access and Administration Policy",
		"category": SEC,
		"for_everyone": False,
		"audience": "IT administrators and anyone with administrator or system-owner rights.",
		"iso": ["A.8.2", "A.8.15"],
		"summary": "Extra controls for accounts that can change systems, users or security settings.",
		"purpose": "This policy controls the use of privileged access, which could cause serious harm if misused "
		"or stolen.",
		"sections": [
			(
				"Rules",
				[
					"Privileged access is approved by management, limited to named individuals and reviewed every "
					"three months.",
					"Administrators use a separate administrator account for admin tasks and a normal account for "
					"email and browsing.",
					"Multi-factor authentication is required for every privileged account.",
					"Default vendor passwords are changed before systems go live.",
					"Administrator activity on key systems is logged, and logs are protected from change and "
					"reviewed regularly.",
				],
			),
		],
	},
	{
		"code": "ISP-14",
		"title": "Backup and Recovery Policy",
		"category": SEC,
		"for_everyone": False,
		"audience": "IT staff and system owners.",
		"iso": ["A.8.13"],
		"summary": "Business data is backed up regularly, kept safe, and restores are tested.",
		"purpose": "This policy makes sure information and systems can be recovered after failure, error or attack.",
		"sections": [
			(
				"Rules",
				[
					"Each key system has a documented backup schedule matching how much data the business can "
					"afford to lose.",
					"At least one backup copy is kept offline or in a separate location, protected from "
					"ransomware.",
					"Backups are encrypted where they contain Confidential or Restricted information.",
					"Restores are tested at least every six months and results recorded.",
				],
			),
		],
	},
	{
		"code": "ISP-15",
		"title": "Change and Patch Management Policy",
		"category": SEC,
		"for_everyone": False,
		"audience": "IT staff, system owners and suppliers who change company systems.",
		"iso": ["A.8.8", "A.8.32"],
		"summary": "Changes to systems are planned and approved, and security updates are applied quickly.",
		"purpose": "This policy reduces the risk of outages and security weaknesses caused by changes and "
		"unpatched software.",
		"sections": [
			(
				"Changes",
				[
					"Changes to production systems are recorded, assessed for risk, approved and scheduled.",
					"Emergency changes are recorded and reviewed afterwards.",
					"A way to roll back is prepared before significant changes.",
				],
			),
			(
				"Patching",
				[
					"Critical security updates are applied within 14 days of release, and others within 30 days.",
					"Systems that can no longer receive security updates are replaced or isolated.",
				],
			),
		],
	},
	{
		"code": "ISP-16",
		"title": "Secure Development Policy",
		"category": SEC,
		"for_everyone": False,
		"audience": "Developers and suppliers who build or change software for {company}.",
		"iso": ["A.8.25", "A.8.26", "A.8.27", "A.8.28", "A.8.29"],
		"summary": "Security is built into software from design through testing and release.",
		"purpose": "This policy makes sure software developed for {company} is secure by design.",
		"sections": [
			(
				"Rules",
				[
					"Security requirements are defined with the business requirements for each project.",
					"Code follows secure coding practice, including input validation, safe handling of secrets "
					"and protection against common web vulnerabilities.",
					"Code is reviewed by another developer before release.",
					"Security testing is done before release, and real personal data is not used in test "
					"environments.",
					"Development, test and production environments are kept separate.",
				],
			),
		],
	},
	{
		"code": "ISP-17",
		"title": "Supplier Security Policy",
		"category": SEC,
		"for_everyone": False,
		"audience": "Managers and staff who select, contract or manage suppliers with access to company "
		"information or systems.",
		"iso": ["A.5.19", "A.5.20", "A.5.21", "A.5.22"],
		"summary": "Suppliers that handle company information must meet agreed security requirements.",
		"purpose": "This policy manages the security risks of suppliers and service providers.",
		"sections": [
			(
				"Rules",
				[
					"Suppliers with access to Confidential or Restricted information are assessed before they are "
					"engaged.",
					"Contracts include confidentiality, data protection, incident notification and the right to "
					"review security.",
					"Supplier access is limited to what is needed, and removed when the contract ends.",
					"Key suppliers are reviewed at least once a year.",
				],
			),
		],
	},
	{
		"code": "ISP-18",
		"title": "Business Continuity Policy",
		"category": SEC,
		"for_everyone": False,
		"audience": "Management and heads of department.",
		"iso": ["A.5.29", "A.5.30"],
		"summary": "How {company} keeps operating, and keeps information secure, during disruption.",
		"purpose": "This policy prepares {company} to continue critical services during and after a disruption "
		"such as power or internet loss, severe weather, fire or cyberattack.",
		"sections": [
			(
				"Rules",
				[
					"Critical services and the systems they depend on are identified, with how long each can be "
					"unavailable.",
					"Continuity and recovery plans exist for critical services, with named owners.",
					"Security controls stay in place during disruption, including when using manual workarounds.",
					"Plans are tested at least once a year and updated after tests and real events.",
				],
			),
		],
	},
	{
		"code": "ISP-19",
		"title": "Physical and Environmental Security Policy",
		"category": SEC,
		"for_everyone": True,
		"audience": "All employees, with extra duties for security, facilities and IT staff.",
		"iso": ["A.7.1", "A.7.2", "A.7.3", "A.7.4"],
		"summary": "Protecting premises, offices and equipment rooms from unauthorised entry and damage.",
		"purpose": "This policy protects {company} premises, equipment and information from physical threats.",
		"sections": [
			(
				"Rules",
				[
					"Staff-only areas, offices, server rooms and stores are locked, and access is limited to "
					"authorised staff.",
					"Visitors and contractors are signed in and escorted in restricted areas.",
					"Do not let others follow you through controlled doors without authorisation.",
					"Server and network equipment is protected from fire, water, heat and power failure.",
					"CCTV and alarms are maintained and monitored where installed.",
				],
			),
		],
	},
	# ------------------------------------------------------------------ HR and conduct
	{
		"code": "HRP-01",
		"title": "Code of Conduct",
		"category": HR,
		"for_everyone": True,
		"audience": "All employees.",
		"iso": [],
		"summary": "The standards of behaviour expected of everyone at {company}.",
		"purpose": "This code sets out the standards of honesty, respect and professionalism expected at "
		"{company}.",
		"sections": [
			(
				"Expected behaviour",
				[
					"Treat guests, customers and colleagues with courtesy and respect.",
					"Act honestly and with integrity, and follow the law and company policies.",
					"Arrive on time, fit for work, in proper uniform and appearance.",
					"Respect local laws, culture and religious practices.",
					"Protect company property and use it only for work.",
				],
			),
			(
				"Not acceptable",
				[
					"Theft, fraud, dishonesty or falsifying records.",
					"Working under the influence of alcohol or illegal drugs.",
					"Violence, threats, bullying or harassment.",
					"Accepting personal payments or favours from guests or suppliers contrary to the Anti-Bribery "
					"policy.",
				],
			),
		],
	},
	{
		"code": "HRP-02",
		"title": "Anti-Harassment and Equal Opportunity Policy",
		"category": HR,
		"for_everyone": True,
		"audience": "All employees, and guests and suppliers in their dealings with employees.",
		"iso": [],
		"summary": "Harassment and discrimination are not tolerated, and how to raise a concern.",
		"purpose": "This policy makes {company} a workplace where everyone is treated fairly and with dignity.",
		"sections": [
			(
				"Our commitment",
				[
					"Employment decisions are based on ability and performance, not on nationality, race, religion, "
					"sex, age, disability or any other protected characteristic.",
					"Harassment of any kind, including sexual harassment, is not tolerated, whether by employees, "
					"guests or suppliers.",
				],
			),
			(
				"Raising a concern",
				[
					"Report harassment or discrimination to your manager, HR, or any senior manager you trust.",
					"Complaints are handled confidentially and promptly.",
					"No one will be punished for raising a concern in good faith, and retaliation is a disciplinary "
					"offence.",
				],
			),
		],
	},
	{
		"code": "HRP-03",
		"title": "Conflict of Interest Policy",
		"category": HR,
		"for_everyone": True,
		"audience": "All employees.",
		"iso": [],
		"summary": "Declare any personal interest that could affect your decisions at work.",
		"purpose": "This policy makes sure business decisions are made in the interest of {company}, not for "
		"personal gain.",
		"sections": [
			(
				"Rules",
				[
					"Declare to HR any interest that could conflict with your duties, such as a business you or "
					"your family own that deals with {company}, or a second job.",
					"Do not take part in decisions about suppliers, hiring or contracts where you have a personal "
					"interest.",
					"Declarations are recorded and reviewed by management.",
				],
			),
		],
	},
	{
		"code": "HRP-04",
		"title": "Anti-Bribery, Gifts and Hospitality Policy",
		"category": HR,
		"for_everyone": True,
		"audience": "All employees, especially those dealing with suppliers, officials and purchasing.",
		"iso": [],
		"summary": "No bribes, and rules for accepting or giving gifts and hospitality.",
		"purpose": "This policy prevents bribery and the improper influence of business decisions.",
		"sections": [
			(
				"Rules",
				[
					"Never offer, give, request or accept a bribe or any payment to influence a decision.",
					"Small gifts of low value may be accepted occasionally. Anything more must be declared to your "
					"manager before accepting.",
					"Never accept cash or cash equivalents from suppliers.",
					"Gratuities from guests are handled under the company's service charge and tipping rules.",
					"Report any request for a bribe to management immediately.",
				],
			),
		],
	},
	{
		"code": "HRP-05",
		"title": "Attendance and Leave Policy",
		"category": HR,
		"for_everyone": True,
		"audience": "All employees.",
		"iso": [],
		"summary": "Working hours, recording attendance, and how to request leave.",
		"purpose": "This policy sets out how attendance is recorded and leave is requested and approved.",
		"sections": [
			(
				"Attendance",
				[
					"Record your attendance through the company attendance system at the start and end of each shift.",
					"Tell your manager as early as possible if you will be late or absent.",
					"Absence without notice may be treated as unauthorised and handled under the disciplinary "
					"policy.",
				],
			),
			(
				"Leave",
				[
					"Request leave through the HR system in advance. Leave is taken only once approved.",
					"Sick leave must be reported on the first day, with a medical certificate where required.",
					"Leave entitlements are set out in your contract and follow the Employment Act.",
				],
			),
		],
	},
	{
		"code": "HRP-06",
		"title": "Health and Safety Policy",
		"category": HR,
		"for_everyone": True,
		"audience": "All employees, contractors and visitors.",
		"iso": [],
		"summary": "Working safely, reporting hazards, and what to do in an emergency.",
		"purpose": "This policy protects the health and safety of employees, guests and visitors.",
		"sections": [
			(
				"Rules",
				[
					"Follow safety instructions and use the protective equipment provided.",
					"Report hazards, accidents and near misses to your manager immediately.",
					"Know the emergency exits, assembly points and fire procedures for your area.",
					"Do not operate equipment you have not been trained to use.",
					"Managers carry out risk assessments for their areas and act on findings.",
				],
			),
		],
	},
	{
		"code": "HRP-07",
		"title": "Disciplinary and Grievance Policy",
		"category": HR,
		"for_everyone": True,
		"audience": "All employees.",
		"iso": ["A.6.4"],
		"summary": "A fair process for misconduct, including breaches of security policies, and for raising "
		"grievances.",
		"purpose": "This policy makes sure misconduct and complaints are handled fairly and consistently.",
		"sections": [
			(
				"Disciplinary process",
				[
					"Allegations are investigated before any decision is made.",
					"The employee is told the allegation, sees the evidence and can respond, with a colleague "
					"present if they wish.",
					"Outcomes range from a verbal warning to dismissal, depending on seriousness, and follow the "
					"Employment Act.",
					"Breaches of information security policies are handled through this process.",
					"The employee may appeal a decision in writing within the time set by HR.",
				],
			),
			(
				"Grievances",
				[
					"Raise a grievance with your manager or, if it concerns your manager, with HR.",
					"Grievances are acknowledged and answered within a reasonable time.",
					"Unresolved matters may be referred to the Employment Tribunal as the law allows.",
				],
			),
		],
	},
	{
		"code": "HRP-08",
		"title": "Recruitment and Screening Policy",
		"category": HR,
		"for_everyone": False,
		"audience": "HR and hiring managers.",
		"iso": ["A.6.1", "A.6.2"],
		"summary": "Fair recruitment and background checks before employment, proportionate to the role.",
		"purpose": "This policy makes sure recruitment is fair and that new employees are suitable for their role.",
		"sections": [
			(
				"Rules",
				[
					"Vacancies are filled based on the job description and objective selection criteria.",
					"Identity, right to work, qualifications and references are checked before an offer is final.",
					"Roles with access to Restricted information or cash have additional checks where the law allows.",
					"Every employee receives a written contract and acknowledges the policies that apply to them.",
				],
			),
		],
	},
	{
		"code": "HRP-09",
		"title": "Termination and Exit Policy",
		"category": HR,
		"for_everyone": False,
		"audience": "HR, managers and IT.",
		"iso": ["A.6.5"],
		"summary": "What happens when employment ends: notice, handover, access removal and return of assets.",
		"purpose": "This policy makes sure employment ends fairly and that company information stays protected.",
		"sections": [
			(
				"Rules",
				[
					"Notice periods follow the employment contract and the Employment Act.",
					"Managers arrange handover of work and information before the last day.",
					"IT removes all system access on the last day, or immediately for dismissals.",
					"All company assets are returned under the Asset Management and Return of Assets Policy.",
					"The employee is reminded that confidentiality obligations continue after employment.",
					"For foreign employees, HR arranges work permit cancellation and travel as required by law "
					"and the contract.",
				],
			),
		],
	},
]

FOOTER_SECTIONS = [
	(
		"Compliance",
		[
			"Breaching this policy may lead to disciplinary action under the Disciplinary and Grievance Policy, "
			"and, where the law is broken, to legal action.",
			"Exceptions must be approved in writing by management and recorded.",
		],
	),
	(
		"Review",
		[
			"The policy owner reviews this policy at least once a year, and after any significant incident or "
			"change in law or business.",
		],
	),
]


def _section(heading: str, items: list[str]) -> str:
	bullets = "".join(f"<li>{escape(i)}</li>" for i in items)
	return f"<h3>{escape(heading)}</h3><ul>{bullets}</ul>"


def render_body(policy: dict, company: str) -> str:
	def fill(text: str) -> str:
		return text.replace("{company}", company)

	parts = [
		f"<h3>Purpose</h3><p>{escape(fill(policy['purpose']))}</p>",
		f"<h3>Scope</h3><p>{escape(fill(policy['audience']))}</p>",
	]
	for heading, items in policy["sections"]:
		parts.append(_section(heading, [fill(i) for i in items]))
	for heading, items in FOOTER_SECTIONS:
		parts.append(_section(heading, items))
	return "".join(parts)


def policy_doc(policy: dict, company: str) -> dict:
	return {
		"doctype": "HR Policy",
		"title": policy["title"],
		"policy_code": policy["code"],
		"company": company,
		"category": policy["category"],
		"status": "Draft",
		"summary": policy["summary"].replace("{company}", company),
		"body": render_body(policy, company),
		"requires_ack": 1,
		"annual_reack": 1,
		"applies_to": [{"applies_to": "All"}] if policy["for_everyone"] else [],
		"iso_controls": [{"control_code": c, "control_title": ISO_TITLES[c]} for c in policy["iso"]],
	}
