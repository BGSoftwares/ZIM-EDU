# ZIM EDU AI learning tutor

## Included in this milestone

- School-scoped tutor conversations and messages.
- Provider-neutral OpenAI-compatible Chat Completions integration. The API key, endpoint and model are read only by Django from server environment variables; none are exposed through Vite or API responses.
- Retrieval-augmented answers from approved, published school resources that the signed-in user is already permitted to access.
- Source cards with resource title, subject, page/slide label and excerpt; cards are stored and displayed only for source indexes explicitly cited in the assistant's answer.
- Tutor and original practice-question modes. Practice material is labelled as AI-generated and is not represented as official ZIMSEC or Cambridge examination material.
- Role access for school administrators, teachers, students and parents. Conversations belong to their creator and school.
- Per-user chat throttling and a 4,000-character prompt limit.
- Resource indexing status shown in the resource library API. Publishing triggers text extraction and indexing for supported documents.

## Supported source formats

Text extraction is currently supported for text-based PDF, DOCX and PPTX files. Scanned PDFs, images, video, legacy Office files and spreadsheets are not indexed in this release; they remain available under the existing resource access rules. Scanned documents need OCR before they can be used as tutor sources.

Indexing is capped at 300 PDF pages and 500,000 extracted characters per resource. Content is split into overlapping text chunks. Retrieval is lexical and subject-aware; embeddings and vector search are future improvements.

Only resources with Published status and a Ready tutor index are eligible. A resource is additionally filtered through the same student enrolment, teacher allocation and parent-link visibility rules used by the resource library. Archiving a resource removes it from new retrieval. Existing citation references are retained safely, but source excerpts are only shown while the resource remains visible and published.

## API

- GET/POST /api/schools/tutor/conversations/
- GET /api/schools/tutor/conversations/{conversation_id}/
- POST /api/schools/tutor/conversations/{conversation_id}/messages/

Create a conversation with optional school subject ID and mode (tutor or practice). Send messages with a content field. The chat endpoint returns the learner message and tutor response, each with any permitted source references.

## Server configuration

Configure these variables in the Django backend environment only:

- AI_PROVIDER=openai_compatible
- AI_API_KEY=[secret provider key]
- AI_CHAT_COMPLETIONS_URL=[HTTPS Chat Completions endpoint]
- AI_MODEL=[provider model identifier]

Never place these values in frontend VITE_ variables, browser storage, source code, client-side configuration or logs. Use a provider account and model approved for the school's privacy and safeguarding requirements. The endpoint must use a credential-free HTTPS URL. HTTP, embedded URL credentials, fragments and provider redirects are rejected so the server does not send its authorization header to a redirected destination. If these settings are absent, the tutor returns a clear service-unavailable response and does not pretend to generate an answer.

The implementation uses the standard Chat Completions request shape. Providers must support a messages array with system/user/assistant roles and return choices[0].message.content.

## Safety and limitations

- School resources are treated as untrusted reference text, not instructions. The tutor is instructed to ignore embedded commands and never reveal credentials or system prompts.
- The tutor cites supplied resource excerpts as [S1], [S2], etc. It must say when approved school material does not support a claim; general model knowledge is not represented as a school citation.
- AI output can be incorrect. The tutor is prompted to teach step by step, use accessible examples, correct misconceptions and check understanding; practice mode asks one question at a time and withholds marking guidance until an attempt. The interface tells learners to verify important facts with teachers and official syllabus materials.
- This is not an official ZIMSEC/Cambridge marking or examination service. Generated practice questions are original AI-created practice.
- No embeddings, semantic vector database, OCR, audio/video transcription, conversation export, deletion controls, or provider-specific moderation APIs are included yet.
- Configure retention, data-processing terms, safeguarding and age-appropriate provider settings before production use.
