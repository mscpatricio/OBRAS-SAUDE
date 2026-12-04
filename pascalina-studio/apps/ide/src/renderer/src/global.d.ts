import type { ApiPascalina } from '../../comum/api';

declare global {
  interface Window {
    pascalina: ApiPascalina;
  }
}
