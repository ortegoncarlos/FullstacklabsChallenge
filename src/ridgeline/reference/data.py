"""ReferenceData: indexes over products, cross-reference and customers."""


class ReferenceData:
    products = ()
    issues = ()

    @classmethod
    def load(cls, root=None):
        return cls()

    @classmethod
    def build(cls, products, cross_reference, customers, issues=()):
        return cls()

    def find_products(self, raw):
        return ()

    def get_product(self, raw):
        return None

    def resolve(self, raw):
        return None

    def lookup_competitor(self, raw, competitor=None):
        return ()

    def find_customers(self, name=None, email=None):
        return ()
