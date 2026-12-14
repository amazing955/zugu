class SMSProviderUnavailable(Exception):
    pass


class SMSProvider:
    def send(self, phone_number, message):
        raise NotImplementedError


class UnconfiguredSMSProvider(SMSProvider):
    def send(self, phone_number, message):
        raise SMSProviderUnavailable('No emergency SMS provider is configured.')
