// Les deux gestes après un paiement : envoyer le reçu sur WhatsApp, ou l'ouvrir pour l'imprimer
import { receiptWhatsApp } from "../api";
import type { Payment } from "../api";
import { openExternal } from "../native";
import { attempt } from "./ui";

export default function ReceiptActions({ payment, big = false }: { payment: Payment; big?: boolean }) {
  const size = big ? "" : " btn-sm";
  return (
    <div className={big ? "receipt-actions receipt-actions-big" : "receipt-actions"}>
      <button
        className={`btn btn-whatsapp${size}`}
        onClick={() =>
          attempt(async () => {
            const link = await receiptWhatsApp(payment.id);
            await openExternal(link.url);
          })
        }
      >
        Envoyer sur WhatsApp
      </button>
      <button className={`btn btn-ghost${size}`} onClick={() => attempt(() => openExternal(payment.recu_url))}>
        Voir le reçu
      </button>
    </div>
  );
}
