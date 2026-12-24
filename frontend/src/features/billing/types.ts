export type BillingCycle = "monthly" | "yearly";

export type CompanySubscriptionStatus =
  | "pending"
  | "active"
  | "expired"
  | "cancelled";

export interface CompanySubscription {
  id: number;
  module_key: string;
  module_name: string;
  billing_cycle: BillingCycle;
  price_amount: string;
  currency: string;
  status: CompanySubscriptionStatus;
  starts_at: string | null;
  expires_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  payment_status: "pending" | "paid" | "failed" | "refunded" | "not_applicable";
  payments: SubscriptionPayment[];
}

export interface SubscriptionPayment {
  reference: string;
  kind: "initial" | "renewal";
  amount: string;
  currency: string;
  status: "pending" | "paid" | "failed" | "refunded";
  paid_at: string | null;
  created_at: string;
}

export interface CreateSubscriptionRequest {
  module_key: string;
  billing_cycle: BillingCycle;
}

export interface CreateSubscriptionResponse {
  message: string;
  subscription: Pick<
    CompanySubscription,
    | "id"
    | "module_key"
    | "module_name"
    | "billing_cycle"
    | "price_amount"
    | "currency"
    | "status"
  >;
}

export interface CreatePaymentOrderRequest {
  subscription_id: number;
}

export interface CreatePaymentOrderResponse {
  payment_reference: string;
  razorpay_order_id: string;
  amount: number;
  currency: string;
  key_id: string;
}

export interface VerifyPaymentRequest {
  payment_reference: string;
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}

export interface VerifyPaymentResponse {
  message: string;
  payment_status: "paid";
  subscription: Pick<
    CompanySubscription,
    "id" | "module_key" | "status" | "starts_at" | "expires_at"
  >;
}

