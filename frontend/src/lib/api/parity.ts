/**
 * Compile-time parity between the hand-written contract and the API's schema.
 *
 * `types.ts` was written in P8, before FastAPI existed, so there was nothing to
 * generate from. The API now publishes an OpenAPI schema
 * (`shared/openapi/lumasense-api.json`), and `schema.d.ts` is generated from it
 * — but the app's call sites still import the hand-written types.
 *
 * Rather than churn every call site, this file makes the two provably agree.
 * Each assertion below fails **at type-check time** if the server changes a
 * field the client still expects, or renames one the client still sends. A
 * mismatch that would otherwise be a runtime error in a clinic becomes a build
 * error here.
 *
 * Nothing imports this module. `tsc` checks it, which is the point.
 */
import type { components } from './schema';
import type {
  ApiErrorBody,
  CurrentUser,
  LinkedChild,
  LoginRequest,
  ParticipantSummary,
  TokenPair,
  UploadTicket,
  VideoSummary,
} from './types';

type Schemas = components['schemas'];

/** Fails to compile unless `Actual` is assignable to `Expected`. */
type AssertAssignable<Expected, Actual extends Expected> = Actual;

// --- auth --------------------------------------------------------------------

type _LoginRequest = AssertAssignable<LoginRequest, Schemas['LoginRequest']>;
type _CurrentUser = AssertAssignable<CurrentUser, Schemas['CurrentUser']>;
type _TokenPair = AssertAssignable<Omit<TokenPair, 'token_type'>, Schemas['TokenPairResponse']>;

// --- participants ------------------------------------------------------------

type _ParticipantSummary = AssertAssignable<ParticipantSummary, Schemas['ParticipantSummary']>;

// --- the parent recording flow -----------------------------------------------
// The web recorder branches on `upload_mode` and posts to `upload_endpoint`,
// neither of which the client chooses — the server decides both. A rename or a
// dropped variant there is invisible until a family in a clinic waiting room
// hits it, so it is asserted here and caught by `tsc` instead.

type _UploadTicket = AssertAssignable<UploadTicket, Schemas['UploadTicket']>;
type _VideoSummary = AssertAssignable<VideoSummary, Schemas['VideoSummary']>;
type _LinkedChild = AssertAssignable<LinkedChild, Schemas['LinkedChild']>;

// --- errors ------------------------------------------------------------------

type _ApiErrorBody = AssertAssignable<ApiErrorBody, Schemas['ApiErrorBody']>;

/**
 * Referenced so the assertions above are not reported as unused. Reading this
 * value proves nothing; failing to compile it proves everything.
 */
export type ContractParity = [
  _LoginRequest,
  _CurrentUser,
  _TokenPair,
  _ParticipantSummary,
  _UploadTicket,
  _VideoSummary,
  _LinkedChild,
  _ApiErrorBody,
];
