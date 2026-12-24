import api from "../../shared/api/axios";

import type {
  CompanySubscription,
  CreatePaymentOrderRequest,
  CreatePaymentOrderResponse,
  CreateSubscriptionRequest,
  CreateSubscriptionResponse,
  VerifyPaymentRequest,
  VerifyPaymentResponse,
} from "./types";

export async function getSubscriptions(): Promise<CompanySubscription[]> {
  const response = await api.get<CompanySubscription[]>(
    "/billing/subscriptions/",
  );

  return response.data;
}

export async function createSubscription(
  payload: CreateSubscriptionRequest,
): Promise<CreateSubscriptionResponse> {
  const response = await api.post<CreateSubscriptionResponse>(
    "/billing/subscriptions/",
    payload,
  );

  return response.data;
}

export async function createPaymentOrder(
  payload: CreatePaymentOrderRequest,
): Promise<CreatePaymentOrderResponse> {
  const response = await api.post<CreatePaymentOrderResponse>(
    "/billing/payments/create-order/",
    payload,
  );

  return response.data;
}

export async function verifyPayment(
  payload: VerifyPaymentRequest,
): Promise<VerifyPaymentResponse> {
  const response = await api.post<VerifyPaymentResponse>(
    "/billing/payments/verify/",
    payload,
  );

  return response.data;
}

export async function cancelSubscription(
  subscriptionId: number,
): Promise<{
  message: string;
  subscription_id: number;
  status: CompanySubscription["status"];
}> {
  const response = await api.post<{
    message: string;
    subscription_id: number;
    status: CompanySubscription["status"];
  }>(`/billing/subscriptions/${subscriptionId}/cancel/`);

  return response.data;
}

export async function renewSubscription(
  subscriptionId: number,
): Promise<CreatePaymentOrderResponse> {
  const response = await api.post<CreatePaymentOrderResponse>(
    `/billing/subscriptions/${subscriptionId}/renew/`,
    {},
  );
  return response.data;
}

