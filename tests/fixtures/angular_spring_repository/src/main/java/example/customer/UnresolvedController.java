package example.customer;

import org.springframework.web.bind.annotation.RestController;

@RestController
public class UnresolvedController {
    public UnresolvedController(MissingService service) {}
}
