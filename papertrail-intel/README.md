# papertrail-intel

Document intelligence pipeline for invoices, contracts, and operational PDFs. The
starter code keeps the extraction contract simple so Azure Document Intelligence, AWS
Textract, GPT, or Claude can be plugged in cleanly.

```bash
python -m papertrail_intel.pipeline examples/invoice.txt
```
