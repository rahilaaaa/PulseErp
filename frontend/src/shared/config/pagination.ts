const configuredPageSize = Number(import.meta.env.VITE_PAGINATION_PAGE_SIZE);

export const PAGINATION_PAGE_SIZE = Number.isInteger(configuredPageSize) && configuredPageSize > 0
  ? configuredPageSize
  : 5;
