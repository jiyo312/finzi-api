import uuid
from decimal import ROUND_HALF_UP, Decimal

from .interfaces import ITransactionRepository
from .schemas import TransactionCreate, TransactionItemResponse, TransactionResponse

CENT = Decimal("0.01")


class TransactionService:
    def __init__(self, transaction_repository: ITransactionRepository):
        self._transaction_repository = transaction_repository

    def create(self, data: TransactionCreate) -> TransactionResponse:
        # Calculate each item's amount as quantity * unit_price, rounded to cents
        items = [
            TransactionItemResponse(
                id=uuid.uuid4(),
                item_name=item.item_name,
                quantity=item.quantity,
                unit_price=item.unit_price,
                amount=(item.quantity * item.unit_price).quantize(CENT, rounding=ROUND_HALF_UP),
                category_id=item.category_id,
            )
            for item in data.items
        ]

        # The total is derived: the sum of the item amounts
        transaction = TransactionResponse(
            id=uuid.uuid4(),
            receipt_id=data.receipt_id,
            category_id=data.category_id,
            merchant=data.merchant,
            transaction_date=data.transaction_date,
            total_amount=sum((item.amount for item in items), Decimal("0.00")),
            items=items,
        )

        # Save the transaction and its items; user_id is None until users exist
        self._transaction_repository.create(transaction, user_id=None)
        return transaction
