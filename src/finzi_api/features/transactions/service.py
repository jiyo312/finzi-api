import uuid
from decimal import ROUND_HALF_UP, Decimal

from finzi_api.core.errors import NotFoundError
from finzi_api.features.categories.service import CategoryService
from finzi_api.features.currencies.service import CurrencyService

from .interfaces import ITransactionRepository
from .schemas import TransactionCreate, TransactionItemResponse, TransactionResponse


CENT = Decimal("0.01")
DEFAULT_QUANTITY = Decimal("1")


class TransactionService:
    def __init__(
        self,
        transaction_repository: ITransactionRepository,
        category_service: CategoryService | None = None,
        currency_service: CurrencyService | None = None,
    ):
        # The category and currency services are optional so that listing transactions
        # doesn't need an OpenAI key or the currency table
        self._transaction_repository = transaction_repository
        self._category_service = category_service
        self._currency_service = currency_service

    def list_all(
        self, user_id: uuid.UUID, limit: int, offset: int
    ) -> list[TransactionResponse]:
        # The user's transactions, newest first
        return self._transaction_repository.list_all(user_id, limit, offset)

    def create(self, user_id: uuid.UUID, data: TransactionCreate) -> TransactionResponse:
        if self._category_service is None or self._currency_service is None:
            raise RuntimeError("TransactionService was built without its category or currency service")

        # 404 if the currency doesn't exist
        currency = self._currency_service.get(data.currency_id)

        # The receipt, when there is one, must be the user's own (404 like a missing one)
        if data.receipt_id is not None and not self._transaction_repository.receipt_belongs_to(
            user_id, data.receipt_id
        ):
            raise NotFoundError("Receipt not found")

        # Item categories, when sent, must also be the user's own (404 otherwise)
        for item_category_id in {i.category_id for i in data.items if i.category_id}:
            self._category_service.get(user_id, item_category_id)

        # The user's chosen category (404 if not theirs), or else let the LLM choose one of
        # the user's expense categories for this purchase
        if data.category_id is not None:
            category = self._category_service.get(user_id, data.category_id)
        else:
            category = self._category_service.choose_for_purchase(
                user_id, data.merchant, [item.item_name for item in data.items]
            )

        # Keep each item's amount as sent: it is the reviewed line total.
        # A missing quantity is saved as 1, and the unit price is derived from
        # amount / quantity (informational, so it may differ from the amount by a cent)
        items = []
        for item in data.items:
            quantity = item.quantity if item.quantity is not None else DEFAULT_QUANTITY
            items.append(
                TransactionItemResponse(
                    id=uuid.uuid4(),
                    item_name=item.item_name,
                    quantity=quantity,
                    unit_price=(item.amount / quantity).quantize(CENT, rounding=ROUND_HALF_UP),
                    amount=item.amount,
                    category_id=item.category_id,
                )
            )

        # The total is derived: the sum of the item amounts
        transaction = TransactionResponse(
            id=uuid.uuid4(),
            receipt_id=data.receipt_id,
            category_id=category.id,
            category_name=category.name,
            category_type=category.type,
            currency_id=currency.id,
            currency_code=currency.currency_code,
            currency_symbol=currency.currency_symbol,
            currency_inference_reason=data.currency_inference_reason,
            merchant=data.merchant,
            transaction_date=data.transaction_date,
            total_amount=sum((item.amount for item in items), Decimal("0.00")),
            items=items,
        )

        # Save the transaction and its items, owned by the current user
        self._transaction_repository.create(transaction, user_id=str(user_id))
        return transaction
