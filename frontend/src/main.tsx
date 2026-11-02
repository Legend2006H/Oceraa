import React from 'react';
import ReactDOM from 'react-dom/client';
import { SplitScreenWorkbench } from './components/EvaluationWorkbench/SplitScreenWorkbench';
import { mockEvaluationData } from './data/mockBookletData';
import './index.css';

const searchParams = new URLSearchParams(window.location.search);
const bookletId = searchParams.get('bookletId') || undefined;
const authToken = searchParams.get('token') || undefined;

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <SplitScreenWorkbench
      bookletId={bookletId}
      authToken={authToken}
      initialData={bookletId ? undefined : mockEvaluationData}
    />
  </React.StrictMode>
);
