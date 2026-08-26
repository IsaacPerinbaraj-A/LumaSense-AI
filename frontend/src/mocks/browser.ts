/**
 * MSW in the browser.
 *
 * Started from the providers tree before any query runs, so no request escapes to
 * a backend that is not there.
 */
import { setupWorker } from 'msw/browser';

import { clinicalHandlers } from './handlers-clinical';
import { handlers } from './handlers';

export const worker = setupWorker(...handlers, ...clinicalHandlers);
