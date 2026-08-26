/**
 * MSW on the server.
 *
 * Next.js renders on the server too, so server components and route handlers
 * need the same interception the browser has - otherwise a server-side fetch in
 * mock mode would hit nothing and the page would fail to render.
 */
import { setupServer } from 'msw/node';

import { clinicalHandlers } from './handlers-clinical';
import { handlers } from './handlers';

export const server = setupServer(...handlers, ...clinicalHandlers);
