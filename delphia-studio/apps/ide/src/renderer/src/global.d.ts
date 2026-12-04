import type { ApiDelphia } from '../../comum/api';

declare global {
  interface Window {
    delphia: ApiDelphia;
  }
}
