declare module 'pdfjs-dist' {
  const content: any;
  export default content;
  export const GlobalWorkerOptions: any;
  export const version: string;
  export function getDocument(src: any): any;
}

declare module 'pdfjs-dist/build/pdf.js' {
  const content: any;
  export default content;
  export const GlobalWorkerOptions: any;
  export const version: string;
  export function getDocument(src: any): any;
}

declare module 'pdfjs-dist/build/pdf.worker.min.js?url' {
  const workerUrl: string;
  export default workerUrl;
}
