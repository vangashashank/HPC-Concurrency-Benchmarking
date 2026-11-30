#pragma once
#include "IConcurrentSet.hpp"
#include <memory>
#include <shared_mutex>

class ConcurrentAVL final : public IConcurrentSet {
    struct Node {
        int key, height = 1;
        std::unique_ptr<Node> left, right;
        explicit Node(int k) : key(k) {}
    };
    std::unique_ptr<Node> root_;
    std::size_t count_ = 0;
    mutable std::shared_mutex mutex_;
    static int height(const std::unique_ptr<Node>& n);
    static void update(Node* n);
    static void rotate_left(std::unique_ptr<Node>& n);
    static void rotate_right(std::unique_ptr<Node>& n);
    static void rebalance(std::unique_ptr<Node>& n);
    static bool add(std::unique_ptr<Node>& n, int key);
    static bool erase(std::unique_ptr<Node>& n, int key);
    static int check(const Node* n, long long low, long long high, std::size_t& count);
public:
    bool contains(int key) const override;
    bool insert(int key) override;
    bool remove(int key) override;
    std::size_t size() const override;
    bool validate() const override;
};
