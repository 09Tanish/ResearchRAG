// Refresh may only resume a protected page on this origin.
export function destination(value: FormDataEntryValue | null) {
  if (typeof value === "string" &&
      /^\/(account|library|profile|dashboard|collections)(\?[^#]*)?$/.test(value)) {
    return value;
  }
  return "/account";
}
