import { Button, Modal } from 'antd';

import { DEFAULT_SESSION } from './auth';
import type { AuthSession } from './types';

interface AuthModalProps {
  open: boolean;
  onCancel: () => void;
  onSuccess: (session: AuthSession) => void;
}

export function AuthModal({ open, onCancel, onSuccess }: AuthModalProps) {
  return (
    <Modal open={open} title="体验保险顾问" footer={null} width={420} onCancel={onCancel} centered>
      <p>演示会话使用虚构用户和产品。</p>
      <Button type="primary" onClick={() => onSuccess(DEFAULT_SESSION)}>进入演示</Button>
    </Modal>
  );
}
