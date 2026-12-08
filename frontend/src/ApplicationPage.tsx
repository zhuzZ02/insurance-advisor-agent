import { ArrowLeftOutlined, SafetyCertificateOutlined } from '@ant-design/icons';
import { Alert, Button, Form, Input, InputNumber, Radio, Select, Spin } from 'antd';
import { useEffect, useState } from 'react';

import { ApiError, createQuote, getPricingTemplate, submitApplication } from './api';
import type { PricingField, PricingTemplate, Quote } from './api';
import type { AuthSession } from './types';

interface ApplicationPageProps {
  session: AuthSession;
  onBack: () => void;
  onSessionExpired: () => void;
}

function PricingInput({ name, field, template }: { name: string; field: PricingField; template: PricingTemplate }) {
  const options = field.enum ?? (name === 'plan' ? template.supported_plans : null)
    ?? (name === 'payment_years' ? template.supported_payment_years : null);
  if (options) {
    return <Select options={options.map((option) => ({
      label: String(option), value: field.type === 'integer' ? Number(option) : option,
    }))} />;
  }
  if (field.type === 'boolean') {
    return <Radio.Group><Radio value={true}>是</Radio><Radio value={false}>否</Radio></Radio.Group>;
  }
  if (field.type === 'integer' || field.type === 'number') return <InputNumber />;
  return <Input />;
}

export function ApplicationPage({ session, onBack, onSessionExpired }: ApplicationPageProps) {
  const params = new URLSearchParams(window.location.search);
  const productId = params.get('product_id');
  const itemId = params.get('item_id');
  const [template, setTemplate] = useState<PricingTemplate | null>(null);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [orderId, setOrderId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!productId) return;
    let stale = false;
    getPricingTemplate(productId)
      .then((value) => { if (!stale) setTemplate(value); })
      .catch((reason: Error) => { if (!stale) setError(reason.message); });
    return () => { stale = true; };
  }, [productId]);

  function reportError(reason: unknown) {
    if (reason instanceof ApiError && reason.status === 401) {
      onSessionExpired();
      return;
    }
    setError(reason instanceof Error ? reason.message : '请求失败，请稍后重试');
  }

  async function calculate(parameters: Record<string, unknown>) {
    if (!productId || busy) return;
    setBusy(true);
    setError(null);
    try {
      setQuote(await createQuote(session.user.id, productId, parameters));
    } catch (reason) {
      reportError(reason);
    } finally {
      setBusy(false);
    }
  }

  async function submit({ insuredName }: { insuredName: string }) {
    if (!quote || busy) return;
    setBusy(true);
    setError(null);
    try {
      const order = await submitApplication(session.user.id, quote.id, insuredName, itemId);
      setOrderId(order.id);
    } catch (reason) {
      reportError(reason);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="application-page">
      <header className="advisor-header">
        <div className="brand">
          <span className="brand__mark"><SafetyCertificateOutlined /></span>
          <span><strong>保险商城</strong><small>投保演示</small></span>
        </div>
        <Button icon={<ArrowLeftOutlined />} onClick={onBack}>返回</Button>
      </header>
      <main className="application-shell">
        <section className="application-header">
          <h1>{orderId ? '演示订单' : quote ? '确认报价' : '保费试算'}</h1>
          {productId ? <p>产品编号 {productId}</p> : null}
        </section>
        <section className="application-step-body">
          {error ? <Alert showIcon type="error" message={error} /> : null}
          {!productId ? <Alert type="warning" message="请先选择一个产品" /> : null}
          {productId && !template && !error ? <Spin /> : null}
          {orderId ? (
            <Alert showIcon type="success" message="演示订单已提交" description={orderId} />
          ) : quote ? (
            <Form layout="vertical" onFinish={(values: { insuredName: string }) => void submit(values)}>
              <p>¥{quote.premium} / {quote.payment_period === 'single' ? '趸交' : '年'}</p>
              <Form.Item name="insuredName" label="被保险人（请使用虚构姓名）"
                rules={[{ required: true, whitespace: true }]} initialValue="演示用户">
                <Input maxLength={120} />
              </Form.Item>
              <div className="application-actions">
                <Button disabled={busy} onClick={() => { setQuote(null); setError(null); }}>重新试算</Button>
                <Button type="primary" htmlType="submit" loading={busy}>提交演示订单</Button>
              </div>
            </Form>
          ) : template ? (
            <Form layout="vertical" onFinish={(values) => void calculate(values)}>
              <p>{template.scope}</p>
              {Object.entries(template.parameters_schema.properties).map(([name, field]) => (
                <Form.Item key={name} name={name} label={field.description ?? field.title ?? name}
                  initialValue={field.default}
                  rules={[{ required: template.parameters_schema.required?.includes(name) }]}>
                  {PricingInput({ name, field, template })}
                </Form.Item>
              ))}
              <Button type="primary" htmlType="submit" loading={busy}>测算保费</Button>
            </Form>
          ) : null}
        </section>
      </main>
    </div>
  );
}
