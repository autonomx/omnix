# API transport exceptions

Browser-facing JSON routes have typed request and response contracts in OpenAPI. Streaming and file-transfer routes declare their media type and transport shape there; they do not use JSON response models. Keep this inventory exact and update it with the route implementation.

| Source | Method | Route path | Transport |
|---|---|---|---|
| `src/app/platform/chat/assistant_context/routes.py` | POST | `/api/assistant/context/chat/sessions/{session_id}/messages/stream` | Server-Sent Events |
| `src/app/platform/agent_runtime/api.py` | GET | `/api/agent-runs/{run_id}/events/stream` | Server-Sent Events |
| `src/app/platform/agent_runtime/task_graph_api.py` | GET | `/api/task-graph-runs/{run_id}/events/stream` | Server-Sent Events |
| `src/app/apps/character_interactions/routes.py` | POST | `/api/chat/sessions/{session_id}/live-call/greeting/stream` | Server-Sent Events |
| `src/app/composition/gateway/kernel_routes/core_chat_routes.py` | POST | `/api/chat/sessions/{session_id}/messages/stream` | Server-Sent Events |
| `src/app/composition/gateway/kernel_routes/core_jobs_routes.py` | GET | `/events` | Server-Sent Events |
| `src/app/composition/gateway/kernel_routes/core_jobs_routes.py` | GET | `/api/jobs/events` | Server-Sent Events |
| `src/app/platform/chat/live_chat_speculation.py` | POST | `/api/live/speculation/sessions/{session_id}/stream` | Server-Sent Events |
| `src/app/platform/chat/live_chat_speculation_handshake.py` | POST | `/api/live/speculation/sessions/{session_id}/{generation_id}/stream` | Server-Sent Events |
| `src/app/platform/chat/live_chat_speculation_inline_stream.py` | POST | `/api/live/speculation/sessions/{session_id}/start-stream` | Server-Sent Events |
| `src/app/apps/rpg/edge/api/feature_routes/rpg_narrative_delivery_routes.py` | GET | `/api/rpg/narrative-responses/{response_id}/stream` | Server-Sent Events |
| `src/app/apps/rpg/edge/api/feature_routes/rpg_session_routes.py` | GET | `/api/rpg/sessions/{session_id}/submissions/{submission_id}/stream` | Server-Sent Events |

WebSocket routes are absent from OpenAPI by protocol definition. The gateway and feature routes are:

| Source | Route path |
|---|---|
| `src/app/platform/voice/stt_proxy_routes.py` | `/api/stt/ws/transcribe` |
| `src/app/platform/voice/tts_pcm_websocket.py` | `/api/tts/stream/websocket` |
| `src/app/platform/voice/tts_live_call_websocket.py` | `/api/tts/live-call/websocket` |
| `src/app/platform/live_voice/transport/avatar_websocket.py` | `/api/tts/live-call/avatar-websocket` |
| `src/app/apps/trading/api.py` | `/api/trading/stream` |

HTTP routes below transfer file bytes or redirect the browser. Their OpenAPI responses describe the actual media type, binary schema, redirect status, or empty body. They are documented separately from JSON response models.

| Source | Method | Route path | Transport |
|---|---|---|---|
| `src/app/apps/rpg/edge/api/feature_routes/rpg_session_routes.py` | GET | `/api/rpg/sessions/{session_id}/export` | A campaign package, downloaded as a JSON file (its shape documented) |
| `src/app/apps/rpg/edge/api/feature_routes/rpg_voice_routes.py` | POST | `/api/rpg/sessions/{session_id}/speech-audio` | A sentence's PCM16 audio, streamed as it is synthesized |
| `src/app/apps/story/routes.py` | POST | `/api/story/projects/{project_id}/speech-audio` | A story sentence's PCM16 audio, streamed as it is synthesized (the shared platform speech service) |
| `src/app/apps/story/routes.py` | GET | `/api/story/projects/{project_id}/export/{export_format}` | The story as an EPUB, DOCX or PDF book, downloaded as a named file |
| `src/app/apps/audiobook/routes.py` | DELETE | `/api/audiobook/projects/{project_id}` | 204 No Content |
| `src/app/platform/music/routes.py` | DELETE | `/api/music/projects/{project_id}` | 204 No Content |
| `src/app/platform/music/routes.py` | DELETE | `/api/music/requests/{request_id}` | 204 No Content |
| `src/app/platform/music/routes.py` | DELETE | `/api/music/lyrics/{draft_id}` | 204 No Content |
| `src/app/platform/music/routes.py` | DELETE | `/api/music/exports/{export_id}` | 204 No Content |
| `src/app/platform/music/style_routes.py` | DELETE | `/api/music/styles/{style_id}` | 204 No Content |
| `src/app/platform/music/routes.py` | GET | `/api/music/exports/{export_id}/file` | Finished song, layers or backup as a named file; format-specific media type |
| `src/app/platform/music/routes.py` | GET | `/api/music/versions/{version_id}/lyrics` | The words as LRC or plain text; `text/plain` |
| `src/app/apps/character_interactions/routes.py` | DELETE | `/api/memory-owners/{owner_id}/records/{memory_id}` | 204 No Content |
| `src/app/apps/character_interactions/routes.py` | POST | `/api/memory-owners/{owner_id}/suggestions/{candidate_id}/reject` | 204 No Content |
| `src/app/apps/audiobook/routes.py` | GET | `/api/audiobook/projects/{project_id}/source/download` | Source file bytes; format-specific media type |
| `src/app/apps/audiobook/routes.py` | GET | `/api/audiobook/projects/{project_id}/cover` | JPEG or PNG bytes |
| `src/app/apps/audiobook/routes.py` | GET | `/api/audiobook/projects/{project_id}/previews/{job_id}/audio` | WAV audio bytes |
| `src/app/apps/audiobook/routes.py` | GET | `/api/audiobook/projects/{project_id}/chapters/{chapter_id}/audio` | A finished chapter's WAV audio bytes, with range requests |
| `src/app/apps/audiobook/routes.py` | GET | `/api/audiobook/projects/{project_id}/exports/{export_id}/download` | Audio file bytes; format-specific media type |
| `src/app/platform/assistant_tools/routes.py` | GET | `/api/assistant/tools/connect/google/callback` | 303 OAuth result redirect |
| `src/app/platform/assistant_tools/routes.py` | GET | `/api/assistant/tools/connect/github/callback` | 303 OAuth result redirect |
| `src/app/composition/gateway/kernel_routes/core_assets_routes.py` | GET | `/api/assets/{asset_id}/audio` | Audio file bytes with Range support; media type from the asset |
| `src/app/composition/gateway/kernel_routes/core_assets_routes.py` | GET | `/api/assets/{asset_id}/download` | Asset file bytes as an attachment; media type from the asset |
| `src/app/security/auth/routes.py` | GET | `/api/auth/local/callback` | 303 launcher sign-in redirect that sets the session cookies |
| `src/app/security/auth/routes.py` | GET | `/api/auth/oidc/login` | 302 redirect to the identity provider |
| `src/app/security/auth/routes.py` | GET | `/api/auth/oidc/callback` | 303 sign-in result redirect that sets the session cookies |
| `src/app/security/auth/routes.py` | POST | `/api/auth/logout` | 204 empty response that clears the session cookies |
| `src/app/security/auth/routes.py` | POST | `/api/auth/email` | 204 empty response after the account's email changes |
| `src/app/security/auth/routes.py` | POST | `/api/auth/invites/{invite_id}/revoke` | 204 empty response after an invite link is revoked |
| `src/app/security/auth/routes.py` | GET | `/api/auth/google/login` | 302 redirect to Google |
| `src/app/security/auth/routes.py` | GET | `/api/auth/google/callback` | 303 Google sign-in result redirect that sets the session cookies |
| `src/app/security/auth/routes.py` | GET | `/api/auth/google/desktop/begin` | 302 redirect to Google that binds the system browser to a desktop sign-in, or an HTML page when the link has expired |
| `src/app/platform/agent_runtime/preview_api.py` | GET | `/api/agent-runs/{run_id}/workspace-preview/{asset_path}` | Allowlisted preview file bytes or HTML source text |
| `src/app/platform/characters/live2d_avatar.py` | GET | `/api/character-live2d/runtime/{filename}` | Runtime script or binary bytes |
| `src/app/platform/characters/live2d_avatar.py` | GET | `/api/character-live2d/assets/{asset_id}/{asset_path}` | Live2D model asset bytes |
| `src/app/platform/characters/live2d_avatar.py` | GET | `/api/character-live2d/previews/{model_id}` | Avatar preview image bytes |
| `src/app/platform/characters/assistant_defaults.py` | GET | `/api/assistant-defaults/portrait` | The bundled assistant's portrait, PNG image bytes |
| `src/app/platform/voice/live_voice_cue_asset_routes.py` | GET | `/api/voice/cues/{voice_id}/{cue_id}/{variant_id}.wav` | WAV audio bytes |
| `src/app/platform/voice/voice_studio_routes.py` | DELETE | `/api/voice/scripts/{script_id}` | 204 No Content |
| `src/app/platform/voice/voice_studio_routes.py` | POST | `/api/voice/takes/{take_id}/pin` | 204 No Content |
| `src/app/platform/voice/voice_studio_routes.py` | GET | `/api/voice/transcripts/{asset_id}/export` | SRT, WebVTT, plain-text or JSON transcript download |
| `src/app/platform/voice/automation_routes.py` | POST | `/mcp/voice` | MCP over HTTP: a JSON-RPC 2.0 response or batch array, or 202 with no body when only notifications were sent |
| `src/app/platform/image/routes/assets.py` | GET | `/api/assets/{asset_id}/file` | Allowlisted image bytes |
| `src/app/apps/rpg/edge/api/feature_routes/rpg_map_editor_routes.py` | POST | `/api/rpg/map-editor/export` | Validated JSON document download |
| `src/app/apps/rpg/edge/api/feature_routes/rpg_world_bundle_routes.py` | GET | `/api/rpg/worlds/{world_id}/export` | ZIP archive bytes |
| `src/app/apps/rpg/edge/api/feature_routes/rpg_world_sharing_routes.py` | GET | `/api/rpg/world-catalog/{entry_id}/cover` | Community world cover image bytes |
| `src/app/composition/gateway/kernel_routes/__init__.py` | GET | `/metrics` | Prometheus text exposition |
| `src/app/apps/trading/strategy_api.py` | DELETE | `/api/trading/strategies/{strategy_id}` | 204 No Content |
| `src/app/apps/trading/alerts_notify_api.py` | DELETE | `/api/trading/notifications/email` | 204 No Content |
| `src/app/apps/trading/alerts_notify_api.py` | DELETE | `/api/trading/notifications/push/subscriptions/{subscription_id}` | 204 No Content |
| `src/app/apps/trading/snapshots_api.py` | GET | `/api/trading/snapshots/{snapshot_id}.png` | PNG chart snapshot bytes |
| `src/app/apps/trading/snapshots_api.py` | DELETE | `/api/trading/snapshots/{snapshot_id}` | 204 No Content |

The only internal route excluded from OpenAPI is `POST /api/hermes/assistant/tools/execute`, the service-token assistant-tool executor. It is mounted through `FeatureModule.internal_routers` and retains its explicit `require_service_token` dependency. Internal routes are not a general-purpose exception category; new internal handlers must use the feature's internal router and service-token authorization.

A route must not use `include_in_schema=False` merely because it is experimental. Browser-facing JSON routes require typed request and response models. File-transfer and redirect routes must document their response media type or status as shown above.

## Web client types outside the gateway contract

Web code types gateway calls with the generated OpenAPI types (`web/src/api/generated/core.ts` and each feature's `api/generated.ts`), and stream messages with the Zod schemas in `web/src/api/schemas/` and next to each protocol's types. The declarations below have names that look like API contracts but describe something else: another service's protocol, a browser-internal message, or a document the web client owns. The `web_handwritten_api_types` metric skips them. Each row must match at least one declaration (the metric refuses stale rows), and a pattern covers only the files and names it states.

| Web source | Type | What it describes |
|---|---|---|
| `web/src/features/assistant/workspace/provider-adapters.ts` | `*` | Request and response bodies of external provider HTTP APIs (Anthropic Messages, OpenAI Chat Completions) |
| `web/src/features/assistant/workspace/provider.ts` | `Model*` | The browser's model provider interface |
| `web/src/features/assistant/workspace/speech-services.ts` | `*` | The speech service's HTTP protocol (a separate speech host, not the gateway) |
| `web/src/features/assistant/workspace/tool-registry.ts` | `ToolExecutionRequest` | Calls into the browser's tool registry |
| `web/src/features/assistant/workspace/events.ts` | `AssistantWorkspaceEventPayload` | Records of the browser event store |
| `web/src/features/assistant/workspace/companion-initiative-arbiter.ts` | `CompanionInitiativeRequest` | Arbitration between the browser's initiative sources |
| `web/src/features/assistant/workspace/desktop-companion-delivery.ts` | `DesktopCompanionDeliveryRequest` | An entry of the browser's delivery queue |
| `web/src/features/assistant/workspace/desktop-companion-expression-enricher.ts` | `MutableDeliveryRequest` | The same queue entry while it is enriched |
| `web/src/features/assistant/workspace/desktop-temporal-capture.ts` | `TemporalDesktopPayload` | A browser capture result, later mapped into `AssistantContextChatRequest` and `DesktopCompanionObserveRequest` fields |
| `web/src/features/assistant/workspace/live-voice-cue-asset-bridge.ts` | `*Payload` | Window event details between the voice cue modules |
| `web/src/features/assistant/workspace/live-voice-unified-audio-controller.ts` | `LiveVoiceRequestPayload` | The browser correlation id (`live_voice_turn_id`) the chat request carries for fetch middleware; the gateway ignores it |
| `web/src/features/storyteller/storyModel.ts` | `StoryGenerationRequest` | Mutation variables; the wire body is `CreateJobRequest` |
| `web/src/features/trading/indicators/indicatorWorkerProtocol.ts` | `IndicatorWorker*` | Messages to and from the indicator Web Worker |
| `web/src/features/trading/indicators/indicatorScheduler.ts` | `PendingRequest` | The scheduler's record of a worker request |
| `web/src/features/trading/persistence/workspaceDocument.ts` | `*` | Trading workspace document content, stored in `TradingDocument.payload` and owned by the web client |
| `web/src/features/trading/tradingWatchlistModel.ts` | `WatchlistPayload` | Watchlist document content in `TradingDocument.payload` |
| `web/src/features/trading/tradingFormula.ts` | `TradingFormulaPayload` | Formula document content in `TradingDocument.payload` |
| `web/src/features/trading/tradingWatchlistModel.ts` | `WatchlistFlagsPayload` | Watchlist flag document content in `TradingDocument.payload` |
| `web/src/features/trading/drawings/drawingDocument.ts` | `DrawingDocumentPayload` | Drawing document content in `TradingDocument.payload` |
| `web/src/features/trading/scripts/scriptsApi.ts` | `ScriptPayload` | Script document content in `TradingDocument.payload` |
| `web/src/features/trading/drawings/tools/types.ts` | `DrawingActionRequest` | What a drawing's context action asks of the chart (open the order ticket, say) |
| `web/src/features/trading/intrabarData.ts` | `IntrabarRequest` | A request to the browser's intrabar loader and cache; the wire request is the query of `GET /api/trading/bars/intrabar` |
| `web/src/features/rpg/api/rpgGenesis.ts` | `LooseRequest` | The new-game form's fields before `withRpgGenesisContract` folds them into the genesis contract (the wire body is `RpgNewGameRequestBody`) |
| `web/src/features/rpg/RpgWorldGenerationDashboard.tsx` | `RetryRequest` | Mutation variables; the wire body is the generation review retry request |
| `web/src/features/rpg/rpgTurnUiStore.ts` | `CachedResponse` | A turn response the fetch middleware keeps per session to replay into the turn UI |

Stream and WebSocket messages are checked at runtime where they enter the app: chat, job event and trading stream messages and job output references in `web/src/api/schemas/streams.ts`; the live STT, PCM control and speculation messages in `web/src/features/assistant/workspace/live-voice-messages.ts`.
