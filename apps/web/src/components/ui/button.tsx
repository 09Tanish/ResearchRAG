import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";
import type { ComponentProps } from "react";

const styles = cva("btn inline-flex items-center justify-center gap-2", {
  variants: { variant: { primary: "primary", quiet: "quiet", outline: "outline-btn" } },
  defaultVariants: { variant: "primary" },
});

export function Button({ asChild, className, variant, ...props }: ComponentProps<"button">
  & VariantProps<typeof styles> & { asChild?: boolean }) {
  const Component = asChild ? Slot : "button";
  return <Component className={twMerge(clsx(styles({ variant }), className))} {...props} />;
}
