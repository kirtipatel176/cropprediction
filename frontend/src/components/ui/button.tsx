import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0071e3]/35 disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        default: "rounded-[8px] bg-[#0071e3] text-[#ffffff] hover:bg-[#0066cc]",
        secondary: "rounded-[8px] bg-[#dbeafe] text-[#0066cc] hover:bg-[#bfdbfe]",
        outline:
          "rounded-[8px] border border-[#e5e7eb] bg-[#ffffff] text-[#1d1d1f] hover:bg-[#f5f5f7]",
        destructive: "rounded-[8px] bg-[#d92d20] text-[#ffffff] hover:bg-[#b42318]",
        link: "rounded-none bg-transparent text-[#0071e3] hover:text-[#0066cc] hover:underline p-0 h-auto",
        ghost: "rounded-[8px] text-[#1d1d1f] hover:bg-[#f5f5f7]",
      },
      size: {
        default: "min-h-[40px] px-4 py-2 text-[14px] leading-[20px]",
        sm: "min-h-[34px] px-3 py-1.5 text-[13px] leading-[18px]",
        lg: "min-h-[46px] px-6 py-2.5 text-[15px] leading-[22px]",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button ref={ref} className={cn(buttonVariants({ variant, size, className }))} {...props} />
  )
);
Button.displayName = "Button";
