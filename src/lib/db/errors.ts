/**
 * Thrown when a resource does not exist OR the caller may not see it.
 * Both cases look identical to the caller (HTTP 404), so the existence of
 * another clinic's patient is never revealed.
 */
export class NotFoundError extends Error {
  constructor(resourceType: string) {
    super(`${resourceType} not found`);
    this.name = "NotFoundError";
  }
}
