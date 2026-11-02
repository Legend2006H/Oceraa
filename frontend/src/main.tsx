import React from 'react';
import ReactDOM from 'react-dom/client';
import { SplitScreenWorkbench } from './components/EvaluationWorkbench/SplitScreenWorkbench';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <SplitScreenWorkbench />
  </React.StrictMode>
);
